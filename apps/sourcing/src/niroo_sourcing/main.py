from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request

from niroo_common.body_limit import BodyLimit
from niroo_common.bus import KafkaConsumer
from niroo_common.health import health_router
from niroo_common.platform import build_clients, internal_client
from niroo_common.problems import install_problem_handlers
from niroo_common.security import TokenVerifier
from niroo_common.telemetry import metrics_router, setup_telemetry
from niroo_sourcing import publishing, routes
from niroo_sourcing.runtime import Runtime
from niroo_sourcing.settings import Settings, get_settings
from niroo_sourcing.storage import MemoryStorage, S3Storage, Storage


def build_runtime(
    settings: Settings,
    *,
    http: httpx.AsyncClient,
    storage: Storage | None = None,
    verifier: TokenVerifier | None = None,
) -> Runtime:
    tokens, platform = build_clients(settings, http)
    if storage is None:
        storage = MemoryStorage() if settings.storage == "memory" else S3Storage(settings)
    return Runtime(
        settings=settings,
        http=http,
        tokens=tokens,
        platform=platform,
        api=internal_client(settings, tokens, http, settings.api_internal_url),
        chat=internal_client(settings, tokens, http, settings.chat_internal_url),
        storage=storage,
        verifier=verifier
        or TokenVerifier(jwks_url=settings.oidc_jwks_url, issuer=settings.oidc_issuer, http=http),
        ai=settings.language_model(),
    )


def create_app(settings: Settings | None = None, *, runtime: Runtime | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        http = httpx.AsyncClient(timeout=30)
        rt = runtime or build_runtime(settings, http=http)
        if isinstance(rt.storage, S3Storage):
            await rt.storage.ensure_bucket()
        app.state.runtime = rt
        app.state.verifier = rt.verifier
        app.state.audience = settings.internal_audience
        app.state.internal_audience = settings.internal_audience
        consumer: KafkaConsumer | None = None
        if settings.run_consumers and settings.kafka_enabled:
            consumer = KafkaConsumer(
                bootstrap=settings.kafka_bootstrap,
                group="niroo-sourcing",
                topics=publishing.TOPICS,
                handler=publishing.handler(rt),
            )
            await consumer.start()
        try:
            yield
        finally:
            if consumer is not None:
                await consumer.stop()
            await http.aclose()

    app = FastAPI(
        title="Niroo Sourcing",
        version="0.1.0",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    install_problem_handlers(app)
    app.add_middleware(BodyLimit)
    app.include_router(routes.router)

    async def ready(request: Request) -> None:
        rt: Runtime = request.app.state.runtime
        if isinstance(rt.storage, S3Storage):
            await rt.storage.exists("readyz")

    app.include_router(health_router(ready))
    app.include_router(metrics_router())
    setup_telemetry(
        app, service="niroo-sourcing", endpoint=settings.otel_endpoint, level=settings.log_level
    )
    return app
