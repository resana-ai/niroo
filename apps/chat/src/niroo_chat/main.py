import asyncio
import contextlib
import hmac
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, Any, cast

import httpx
from fastapi import FastAPI, Header, Request
from redis.asyncio import Redis

from niroo_chat import bots, core, inbound, outreach, web
from niroo_chat.models import Update
from niroo_chat.runtime import Runtime
from niroo_chat.settings import Settings, get_settings
from niroo_chat.store import ConversationStore
from niroo_chat.streams import MemoryStreams, RedisStreams, Streams
from niroo_chat.upstream import Upstream
from niroo_common import signing
from niroo_common.body_limit import BodyLimit
from niroo_common.health import health_router
from niroo_common.integrations.sms import Kavenegar
from niroo_common.integrations.speech import Transcriber
from niroo_common.kv import KV, MemoryKV
from niroo_common.platform import build_clients, internal_client
from niroo_common.problems import Problem, install_problem_handlers
from niroo_common.security import TokenVerifier
from niroo_common.telemetry import get_logger, metrics_router, setup_telemetry

log = get_logger("niroo.chat")


def build_runtime(
    settings: Settings,
    *,
    http: httpx.AsyncClient,
    kv: KV | None = None,
    streams: Streams | None = None,
    verifier: TokenVerifier | None = None,
) -> Runtime:
    tokens, platform = build_clients(settings, http)
    if kv is None or streams is None:
        if settings.redis_url.startswith("memory://"):
            kv = kv or MemoryKV()
            streams = streams or MemoryStreams(settings.stream_length)
        else:
            redis = Redis.from_url(settings.redis_url)
            kv = kv or cast(KV, redis)
            blocking = Redis.from_url(
                settings.redis_url,
                socket_timeout=max(settings.poll_timeout_seconds, web.WS_WAIT) + 10,
            )
            streams = streams or RedisStreams(
                blocking, settings.stream_length, settings.conversation_ttl_days
            )
    return Runtime(
        settings=settings,
        http=http,
        kv=kv,
        store=ConversationStore(kv, settings.conversation_ttl_days),
        streams=streams,
        tokens=tokens,
        platform=platform,
        api=Upstream(internal_client(settings, tokens, http, settings.api_internal_url)),
        agent=internal_client(settings, tokens, http, settings.agent_internal_url),
        identity=internal_client(settings, tokens, http, settings.identity_internal_url),
        verifier=verifier
        or TokenVerifier(jwks_url=settings.oidc_jwks_url, issuer=settings.oidc_issuer, http=http),
        bots=bots.build(settings, http),
        sms=Kavenegar(
            settings.kavenegar_api_key.get_secret_value(),
            http,
            sender=settings.kavenegar_sender,
            otp_template=settings.kavenegar_otp_template,
        )
        if settings.kavenegar_api_key
        else None,
        speech=Transcriber(
            settings.speech_url,
            http,
            model=settings.speech_model,
            language=settings.speech_language,
            api_key=settings.speech_api_key.get_secret_value() if settings.speech_api_key else None,
        )
        if settings.speech_url
        else None,
    )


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
        pollers: list[asyncio.Task[None]] = []
        if not settings.resana and rt.bots and settings.bot_mode != "off":
            rt.usernames = await bots.usernames(rt.bots)
            if settings.bot_mode == "webhook":
                await bots.register_webhooks(settings, rt.bots)
            else:
                pollers = [
                    asyncio.create_task(
                        bots.poll(platform, bot, rt.kv, lambda u: _accept(rt, settings, u), stop),
                        name=f"poll-{platform}",
                    )
                    for platform, bot in rt.bots.items()
                ]
        try:
            yield
        finally:
            app.state.draining = True
            stop.set()
            for poller in pollers:
                poller.cancel()
            await asyncio.gather(*pollers, return_exceptions=True)
            if rt.tasks:
                with contextlib.suppress(Exception):
                    await asyncio.wait_for(asyncio.gather(*rt.tasks, return_exceptions=True), 10)
            await http.aclose()

    app = FastAPI(
        title="Niroo Chat",
        version="0.1.0",
        summary="Bale, Telegram and web conversations for Niroo",
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url=None,
    )
    install_problem_handlers(app)
    app.add_middleware(BodyLimit)

    @app.post("/webhooks/comms", include_in_schema=False)
    async def comms_webhook(
        request: Request,
        x_resana_signature: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        rt: Runtime = request.app.state.runtime
        raw = await request.body()
        if not signing.verify(
            raw, x_resana_signature, settings.comms_webhook_secret.get_secret_value()
        ):
            raise Problem(401, "unauthenticated", "bad webhook signature")
        await _accept(rt, settings, Update.model_validate_json(raw))
        return {"ok": True}

    @app.post("/hooks/messenger", include_in_schema=False)
    async def core_messenger_hook(
        request: Request, authorization: Annotated[str | None, Header()] = None
    ) -> dict[str, Any]:
        rt: Runtime = request.app.state.runtime
        if not settings.resana:
            raise Problem(404, "not-found")
        delivery = await core.verify(rt.verifier, authorization, await request.body())
        update = core.update_of(delivery)
        if update is not None:
            await _accept(rt, settings, update)
        return {"ok": True}

    @app.post("/webhooks/{platform}/{secret}", include_in_schema=False)
    async def bot_webhook(
        platform: str,
        secret: str,
        request: Request,
        x_telegram_bot_api_secret_token: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        rt: Runtime = request.app.state.runtime
        expected = settings.webhook_secret.get_secret_value()
        if platform not in rt.bots or not hmac.compare_digest(secret, expected):
            raise Problem(404, "not-found")
        header = x_telegram_bot_api_secret_token
        if (platform == "telegram" and header is None) or (
            header is not None and not hmac.compare_digest(header, expected)
        ):
            raise Problem(401, "unauthenticated", "bad webhook secret")
        update = bots.to_update(platform, await request.json())
        if update is not None:
            await _accept(rt, settings, update)
        return {"ok": True}

    async def ready(request: Request) -> None:
        rt: Runtime = request.app.state.runtime
        await rt.kv.get("chat:ready")

    app.include_router(web.internal)
    app.include_router(outreach.router)
    app.include_router(web.public)
    app.include_router(health_router(ready))
    app.include_router(metrics_router())
    setup_telemetry(
        app, service="niroo-chat", endpoint=settings.otel_endpoint, level=settings.log_level
    )
    return app


async def _accept(rt: Runtime, settings: Settings, update: Update) -> None:
    if settings.process_inline:
        await inbound.process(rt, update)
        return
    task = asyncio.create_task(_safe(rt, update), name=f"update-{update.update_id}")
    rt.tasks.add(task)
    task.add_done_callback(rt.tasks.discard)


async def _safe(rt: Runtime, update: Update) -> None:
    try:
        await inbound.process(rt, update)
    except Exception:
        log.exception("chat.update_failed", update_id=update.update_id)
