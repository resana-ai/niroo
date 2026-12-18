from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import cast

import httpx
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from niroo_common.health import health_router
from niroo_common.integrations.sms import Kavenegar
from niroo_common.kv import KV, MemoryKV
from niroo_common.problems import install_problem_handlers
from niroo_common.security import TokenVerifier
from niroo_common.telemetry import metrics_router, setup_telemetry
from niroo_identity import keys, routes
from niroo_identity.runtime import Runtime
from niroo_identity.service import OAuthError
from niroo_identity.settings import Settings, get_settings


async def build_runtime(
    settings: Settings,
    *,
    http: httpx.AsyncClient,
    kv: KV | None = None,
    sessionmaker: async_sessionmaker[AsyncSession] | None = None,
) -> Runtime:
    if sessionmaker is None:
        engine = create_async_engine(settings.database_url, pool_size=5, pool_pre_ping=True)
        sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    if kv is None:
        kv = (
            MemoryKV()
            if settings.redis_url.startswith("memory://")
            else cast(KV, Redis.from_url(settings.redis_url))
        )
    configured = settings.signing_key_pem.get_secret_value() if settings.signing_key_pem else None
    async with sessionmaker() as session, session.begin():
        await session.execute(text("SELECT pg_advisory_xact_lock(4242)"))
        signing = await keys.load(session, configured)
    return Runtime(
        settings=settings,
        sessionmaker=sessionmaker,
        kv=kv,
        http=http,
        keys=signing,
        sms=Kavenegar(
            settings.kavenegar_api_key.get_secret_value(),
            http,
            sender=settings.kavenegar_sender,
            otp_template=settings.kavenegar_otp_template,
        )
        if settings.kavenegar_api_key
        else None,
        verifier=TokenVerifier(
            jwks_url=settings.oidc_jwks_url,
            issuer=settings.issuer,
            static_keys={k.kid: k.private.public_key() for k in signing},
        ),
    )


def create_app(settings: Settings | None = None, *, runtime: Runtime | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        async with httpx.AsyncClient(timeout=15) as http:
            rt = runtime or await build_runtime(settings, http=http)
            app.state.runtime = rt
            app.state.verifier = rt.verifier
            app.state.audience = settings.audience
            app.state.internal_audience = settings.internal_audience
            yield

    app = FastAPI(
        title="Niroo Identity",
        version="0.1.0",
        summary="OAuth 2.1 and OpenID Connect for Niroo: phone and messenger sign-in",
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url=None,
    )
    install_problem_handlers(app)
    app.add_exception_handler(OAuthError, routes.oauth_error)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.public_url],
        allow_methods=["GET", "POST", "PATCH"],
        allow_headers=["Authorization", "Content-Type"],
    )
    app.include_router(routes.router)
    app.include_router(routes.internal)

    async def ready(request: Request) -> None:
        rt: Runtime = request.app.state.runtime
        async with rt.sessionmaker() as session:
            await session.execute(text("SELECT 1"))

    app.include_router(health_router(ready))
    app.include_router(metrics_router())
    setup_telemetry(
        app, service="niroo-identity", endpoint=settings.otel_endpoint, level=settings.log_level
    )
    return app
