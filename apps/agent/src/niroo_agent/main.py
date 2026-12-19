import asyncio
import contextlib
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, Any, cast

import httpx
from fastapi import Depends, FastAPI, Request
from redis.asyncio import Redis

from niroo_agent import consumers, scheduler
from niroo_agent.handler import handle_turn
from niroo_agent.niroo import NirooApi
from niroo_agent.runtime import Runtime
from niroo_agent.settings import Settings, get_settings
from niroo_agent.turns import TurnIn
from niroo_common.body_limit import BodyLimit
from niroo_common.bus import KafkaConsumer
from niroo_common.health import health_router
from niroo_common.kv import KV, MemoryKV
from niroo_common.platform import build_clients, internal_client
from niroo_common.problems import install_problem_handlers
from niroo_common.security import Principal, TokenVerifier, require_service
from niroo_common.telemetry import metrics_router, setup_telemetry


def build_runtime(
    settings: Settings,
    *,
    http: httpx.AsyncClient,
    kv: KV | None = None,
    verifier: TokenVerifier | None = None,
) -> Runtime:
    tokens, platform = build_clients(settings, http)
    if kv is None:
        kv = (
            MemoryKV()
            if settings.redis_url.startswith("memory://")
            else cast(KV, Redis.from_url(settings.redis_url))
        )
    return Runtime(
        settings=settings,
        http=http,
        kv=kv,
        tokens=tokens,
        platform=platform,
        api=NirooApi(internal_client(settings, tokens, http, settings.api_internal_url)),
        chat=internal_client(settings, tokens, http, settings.chat_internal_url),
        verifier=verifier
        or TokenVerifier(jwks_url=settings.oidc_jwks_url, issuer=settings.oidc_issuer, http=http),
        ai=settings.language_model(),
    )


def runtime_of(request: Request) -> Runtime:
    rt: Runtime = request.app.state.runtime
    return rt


Chat = Annotated[Principal, Depends(require_service("niroo-chat"))]


def create_app(settings: Settings | None = None, *, runtime: Runtime | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        http = httpx.AsyncClient(timeout=15)
        rt = runtime or build_runtime(settings, http=http)
        app.state.runtime = rt
        app.state.verifier = rt.verifier
        app.state.audience = settings.internal_audience
        app.state.internal_audience = settings.internal_audience
        stop = asyncio.Event()
        consumer: KafkaConsumer | None = None
        task: asyncio.Task[None] | None = None
        if settings.run_consumers and settings.kafka_enabled:
            consumer = KafkaConsumer(
                bootstrap=settings.kafka_bootstrap,
                group="niroo-agent",
                topics=consumers.TOPICS,
                handler=consumers.handler(rt),
            )
            await consumer.start()
        if settings.run_scheduler:
            task = asyncio.create_task(scheduler.run_forever(rt, stop), name="agent-scheduler")
        try:
            yield
        finally:
            stop.set()
            if task is not None:
                with contextlib.suppress(Exception):
                    await asyncio.wait_for(task, timeout=5)
            if consumer is not None:
                await consumer.stop()
            await http.aclose()

    app = FastAPI(
        title="Niroo Agent",
        version="0.1.0",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    install_problem_handlers(app)
    app.add_middleware(BodyLimit)

    @app.post("/internal/v1/turns")
    async def turns(turn: TurnIn, request: Request, _: Chat) -> dict[str, Any]:
        return await handle_turn(runtime_of(request), turn)

    async def ready(request: Request) -> None:
        await runtime_of(request).kv.get("agent:ready")

    app.include_router(health_router(ready))
    app.include_router(metrics_router())
    setup_telemetry(
        app, service="niroo-agent", endpoint=settings.otel_endpoint, level=settings.log_level
    )
    return app
