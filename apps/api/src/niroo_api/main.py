import asyncio
import contextlib
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import partial
from typing import cast

import httpx
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from starlette.routing import Route
from starlette.types import ASGIApp, Receive, Scope, Send

from niroo_api import core_registration, events, mcp
from niroo_api.api.internal.routes import router as internal_router
from niroo_api.api.middleware import Idempotency, RateLimitHeaders
from niroo_api.api.v1 import agent_requests
from niroo_api.api.v1 import router as v1_router
from niroo_api.db import create_sessionmaker
from niroo_api.runtime import Runtime
from niroo_api.settings import Settings, get_settings
from niroo_common.body_limit import BodyLimit
from niroo_common.bus import KafkaConsumer, KafkaPublisher, MemoryBus, Publisher
from niroo_common.health import health_router
from niroo_common.kv import KV, MemoryKV
from niroo_common.platform import build_clients, internal_client
from niroo_common.problems import install_problem_handlers
from niroo_common.security import TokenVerifier
from niroo_common.spare import Spare
from niroo_common.telemetry import get_logger, setup_telemetry

log = get_logger("niroo.api")


class McpAddress:
    """Answers at ``/mcp`` and ``/mcp/`` whatever path prefix the service has. A mount redirects
    ``/mcp``, and behind a prefix such as ``/api`` to an address that does not exist."""

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        await self._app({**scope, "root_path": "", "path": "/"}, receive, send)


def build_runtime(
    settings: Settings,
    *,
    http: httpx.AsyncClient,
    kv: KV | None = None,
    publisher: Publisher | None = None,
    verifier: TokenVerifier | None = None,
    core_verifier: TokenVerifier | None = None,
) -> Runtime:
    _, sessionmaker = create_sessionmaker(
        settings.database_url,
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
    )
    tokens, platform = build_clients(settings, http)
    if kv is None:
        kv = (
            MemoryKV()
            if settings.redis_url.startswith("memory://")
            else cast(
                KV,
                Spare(
                    Redis.from_url(settings.redis_url, socket_connect_timeout=2, socket_timeout=2),
                    MemoryKV(),
                ),
            )
        )
    return Runtime(
        settings=settings,
        sessionmaker=sessionmaker,
        kv=kv,
        http=http,
        tokens=tokens,
        platform=platform,
        sourcing=internal_client(settings, tokens, http, settings.sourcing_internal_url),
        chat=internal_client(settings, tokens, http, settings.chat_internal_url),
        verifier=verifier
        or TokenVerifier(jwks_url=settings.oidc_jwks_url, issuer=settings.oidc_issuer, http=http),
        publisher=publisher or MemoryBus(),
        ai=settings.language_model(),
        core_verifier=core_verifier
        or (
            TokenVerifier(
                jwks_url=settings.core_token_keys, issuer=settings.core_token_issuer, http=http
            )
            if settings.resana
            else None
        ),
    )


async def _measure(request: Request) -> None:
    try:
        await events.measure(request.app.state.runtime)
    except SQLAlchemyError, OSError:  # the other numbers still answer without the database
        log.warning("outbox.state_unknown")


async def _db_ready(request: Request) -> None:
    rt: Runtime = request.app.state.runtime
    async with rt.sessionmaker() as session:
        await session.execute(text("SELECT 1"))


def create_app(settings: Settings | None = None, *, runtime: Runtime | None = None) -> FastAPI:
    settings = settings or get_settings()

    mcp_app, mcp_manager = mcp.http_app()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        http = httpx.AsyncClient(timeout=10)
        kafka: KafkaPublisher | None = None
        rt = runtime
        if rt is None:
            publisher: Publisher | None = None
            if settings.kafka_enabled:
                kafka = KafkaPublisher(settings.kafka_bootstrap, settings.service_name)
                await kafka.start()
                publisher = kafka
            rt = build_runtime(settings, http=http, publisher=publisher)
        app.state.runtime = rt
        app.state.verifier = rt.verifier
        app.state.audience = settings.oidc_audience
        app.state.internal_audience = settings.internal_audience
        mcp.bind(rt, app)
        stop = asyncio.Event()
        tasks: list[asyncio.Task[object]] = []
        if settings.resana and settings.core_register:
            tasks.append(
                asyncio.create_task(core_registration.register_until_done(rt), name="core")
            )
        consumer: KafkaConsumer | None = None
        if settings.run_relay:
            tasks.append(asyncio.create_task(events.relay_forever(rt, stop), name="outbox-relay"))
        if settings.run_consumers and settings.kafka_enabled and settings.resana:
            consumer = KafkaConsumer(
                bootstrap=settings.kafka_bootstrap,
                group="niroo-api",
                topics=[*events.TOPICS, *events.DEAD],
                handler=events.handler(rt),
                keep=partial(events.keep, rt),
            )
            await consumer.start()
        try:
            async with mcp_manager.run():
                yield
        finally:
            app.state.draining = True
            stop.set()
            for task in tasks:
                if task.get_name() == "core" and not task.done():
                    task.cancel()
            for task in tasks:
                with contextlib.suppress(Exception, asyncio.CancelledError):
                    await asyncio.wait_for(task, timeout=5)
            if consumer is not None:
                await consumer.stop()
            if kafka is not None:
                await kafka.stop()
            if runtime is None:
                await rt.sessionmaker.kw["bind"].dispose()
            await http.aclose()

    app = FastAPI(
        title="Niroo API",
        version="0.1.0",
        summary="AI recruiter for small businesses — from a need to a shortlist, in chat.",
        root_path=settings.root_path,
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
    )
    install_problem_handlers(app)
    app.add_middleware(Idempotency, kv=lambda: app.state.runtime.kv)
    app.add_middleware(RateLimitHeaders)
    app.add_middleware(BodyLimit)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["ETag", "RateLimit-Limit", "RateLimit-Remaining", "RateLimit-Reset"],
    )
    app.include_router(health_router(_db_ready))
    app.include_router(v1_router, prefix="/v1")
    app.include_router(agent_requests.router, prefix="/v1")
    app.include_router(internal_router)
    for path in ("/mcp", "/mcp/"):
        app.router.routes.append(Route(path, endpoint=McpAddress(mcp_app)))
    setup_telemetry(
        app,
        service="niroo-api",
        endpoint=settings.otel_endpoint,
        level=settings.log_level,
        measure=_measure,
    )
    return app
