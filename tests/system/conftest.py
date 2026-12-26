import base64
import hashlib
import os
import secrets
from collections.abc import AsyncIterator, Iterator
from contextlib import AsyncExitStack
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
import respx
from alembic import command
from alembic.config import Config
from asgi_lifespan import LifespanManager
from testcontainers.community.postgres import PostgresContainer

from niroo_agent import consumers as agent_consumers
from niroo_agent.main import build_runtime as build_agent
from niroo_agent.main import create_app as create_agent
from niroo_agent.runtime import Runtime as AgentRuntime
from niroo_agent.settings import Settings as AgentSettings
from niroo_api import events as api_events
from niroo_api.db import SCHEMA
from niroo_api.main import build_runtime as build_api
from niroo_api.main import create_app as create_api
from niroo_api.runtime import Runtime as ApiRuntime
from niroo_api.settings import Settings as ApiSettings
from niroo_chat.main import build_runtime as build_chat
from niroo_chat.main import create_app as create_chat
from niroo_chat.runtime import Runtime as ChatRuntime
from niroo_chat.settings import Settings as ChatSettings
from niroo_common.bus import Handler, MemoryBus
from niroo_common.events import CloudEvent
from niroo_common.kv import MemoryKV
from niroo_common.security import TokenVerifier
from niroo_identity.main import create_app as create_identity
from niroo_identity.models import SCHEMA as IDENTITY_SCHEMA
from niroo_identity.settings import Settings as IdentitySettings
from niroo_sourcing import publishing
from niroo_sourcing.main import build_runtime as build_sourcing
from niroo_sourcing.main import create_app as create_sourcing
from niroo_sourcing.runtime import Runtime as SourcingRuntime
from niroo_sourcing.settings import Settings as SourcingSettings
from niroo_sourcing.storage import MemoryStorage
from niroo_testkit import (
    BOT_TOKENS,
    BotApi,
    Outside,
    bot_update,
    create_app_role,
    create_database,
    drop_database,
)

ROOT = Path(__file__).resolve().parents[2]
API_DIR = ROOT / "apps" / "api"
IDENTITY_DIR = ROOT / "apps" / "identity"
WEB = "http://niroo.test"
IDENTITY = "http://identity.test"
SPEECH = "http://speech.test"
CALLBACK = f"{WEB}/auth/callback"
WEB_SECRET = "system-web-secret"
HOOK = "system-webhook-secret"
COMMON: dict[str, Any] = {
    "oauth_endpoint": f"{IDENTITY}/oauth/token",
    "oidc_issuer": IDENTITY,
    "oidc_jwks_url": f"{IDENTITY}/.well-known/jwks.json",
    "redis_url": "memory://",
    "kafka_bootstrap": "",
    "api_internal_url": "http://api.test",
    "agent_internal_url": "http://agent.test",
    "chat_internal_url": "http://chat.test",
    "sourcing_internal_url": "http://sourcing.test",
}


def migrate(directory: Path, url: str) -> None:
    cfg = Config(str(directory / "alembic.ini"))
    cfg.set_main_option("script_location", str(directory / "migrations"))
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "head")


@pytest.fixture(scope="session")
def databases() -> Iterator[tuple[str, str]]:
    if admin := os.environ.get("NIROO_TEST_PG_ADMIN"):
        create_app_role(admin)
        suffix = secrets.token_hex(6)
        api_name, identity_name = f"niroo_system_{suffix}", f"identity_system_{suffix}"
        try:
            api_url = create_database(admin, api_name, schema=SCHEMA)
            migrate(API_DIR, api_url)
            identity_url = create_database(admin, identity_name, schema=IDENTITY_SCHEMA)
            migrate(IDENTITY_DIR, identity_url)
            yield api_url, identity_url
        finally:
            drop_database(admin, identity_name)
            drop_database(admin, api_name)
        return
    with PostgresContainer(
        "postgres:18-alpine",
        username="postgres",
        password="postgres",
        dbname="niroo",
        driver="asyncpg",
    ) as pg:
        create_app_role(pg.get_connection_url())
        api_url = create_database(pg.get_connection_url(), "niroo", schema=SCHEMA)
        migrate(API_DIR, api_url)
        identity_url = create_database(pg.get_connection_url(), "identity", schema=IDENTITY_SCHEMA)
        migrate(IDENTITY_DIR, identity_url)
        yield api_url, identity_url


@dataclass
class Speech:
    voices: dict[bytes, str] = field(default_factory=dict)
    heard: int = 0

    def __call__(self, request: httpx.Request) -> httpx.Response:
        for audio, transcript in self.voices.items():
            if audio in request.content:
                self.heard += 1
                return httpx.Response(200, json={"text": transcript})
        return httpx.Response(503, json={"error": "model not loaded"})


def message_of(sent: dict[str, Any]) -> dict[str, Any]:
    rows = (sent.get("reply_markup") or {}).get("inline_keyboard") or []
    return {
        "text": sent.get("text", ""),
        "buttons": [
            [
                {"text": b["text"], "data": b["callback_data"]}
                if "callback_data" in b
                else {"text": b["text"], "url": b.get("url", "")}
                for b in row
            ]
            for row in rows
        ],
        "raw": sent,
    }


@dataclass
class Session:
    token: str
    sub: str
    phone: str


@dataclass
class Stack:
    http: httpx.AsyncClient
    bots: BotApi
    outside: Outside
    speech: Speech
    api: ApiRuntime
    agent: AgentRuntime
    chat: ChatRuntime
    sourcing: SourcingRuntime
    bus: MemoryBus
    verifier: TokenVerifier
    routes: dict[str, list[Handler]] = field(default_factory=dict)
    seen: int = 0
    dispatched: list[CloudEvent] = field(default_factory=list)
    updates: int = 1000

    async def pump(self, rounds: int = 10) -> int:
        total = 0
        for _ in range(rounds):
            await api_events.relay_once(self.api)
            fresh = self.bus.messages[self.seen :]
            self.seen = len(self.bus.messages)
            if not fresh:
                break
            for topic, _, value in fresh:
                event = CloudEvent.from_bytes(value)
                self.dispatched.append(event)
                for handler in self.routes.get(topic, []):
                    await handler(event)
                total += 1
        return total

    def sent_to(self, chat_ref: str) -> list[dict[str, Any]]:
        return [message_of(m) for m in self.bots.sent_to(chat_ref)]

    async def bot(
        self,
        platform: str,
        chat_ref: str,
        *,
        text: str | None = None,
        callback: str | None = None,
        voice: tuple[str, int] | None = None,
        document: tuple[str, str, str] | None = None,
        contact: tuple[str, str] | None = None,
        name: str = "Maryam",
    ) -> list[dict[str, Any]]:
        before = len(self.bots.sent_to(chat_ref))
        self.updates += 1
        update = bot_update(
            self.updates,
            chat_ref,
            text=text,
            callback=callback,
            voice=voice,
            document=document,
            contact=contact,
            name=name,
        )
        headers = {"X-Telegram-Bot-Api-Secret-Token": HOOK} if platform == "telegram" else {}
        response = await self.http.post(
            f"http://chat.test/webhooks/{platform}/{HOOK}", json=update, headers=headers
        )
        assert response.status_code == 200, response.text
        await self.pump()
        return [message_of(m) for m in self.bots.sent_to(chat_ref)[before:]]

    async def authorize(self) -> tuple[str, str, str]:
        verifier = secrets.token_urlsafe(48)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
        state = secrets.token_urlsafe(8)
        started = await self.http.get(
            f"{IDENTITY}/oauth/authorize",
            params={
                "response_type": "code",
                "client_id": "niroo-web",
                "redirect_uri": CALLBACK,
                "scope": "openid profile phone offline_access",
                "state": state,
                "code_challenge": challenge.rstrip(b"=").decode(),
                "code_challenge_method": "S256",
            },
        )
        assert started.status_code == 303, started.text
        flow = parse_qs(urlparse(started.headers["location"]).query)["flow"][0]
        return flow, verifier, state

    async def finish(self, redirect: str, verifier: str, state: str) -> Session:
        query = parse_qs(urlparse(redirect).query)
        assert query["state"] == [state]
        tokens = await self.http.post(
            f"{IDENTITY}/oauth/token",
            data={
                "grant_type": "authorization_code",
                "code": query["code"][0],
                "redirect_uri": CALLBACK,
                "code_verifier": verifier,
            },
            auth=("niroo-web", WEB_SECRET),
        )
        assert tokens.status_code == 200, tokens.text
        access = tokens.json()["access_token"]
        claims = await self.verifier.verify(access, audience="niroo")
        return Session(access, str(claims["sub"]), str(claims["phone_number"]))

    async def login_by_phone(self, phone: str, name: str) -> Session:
        flow, verifier, state = await self.authorize()
        sent = await self.http.post(f"{IDENTITY}/v1/flows/{flow}/code", json={"phone": phone})
        assert sent.status_code == 200, sent.text
        verified = await self.http.post(
            f"{IDENTITY}/v1/flows/{flow}/verify",
            json={"code": sent.json()["dev_code"], "name": name},
        )
        assert verified.status_code == 200, verified.text
        return await self.finish(verified.json()["redirect"], verifier, state)

    async def login_by_messenger(
        self, platform: str, chat_ref: str, phone: str, name: str
    ) -> Session:
        flow, verifier, state = await self.authorize()
        link = await self.http.post(
            f"{IDENTITY}/v1/flows/{flow}/messenger", json={"platform": platform}
        )
        nonce = link.json()["url"].split("start=login_", 1)[1]
        asked = await self.bot(platform, chat_ref, text=f"/start login_{nonce}", name=name)
        keyboard = asked[-1]["raw"]["reply_markup"]["keyboard"]
        assert keyboard[0][0]["request_contact"] is True
        await self.bot(platform, chat_ref, contact=(phone.lstrip("+"), chat_ref), name=name)
        done = (await self.http.get(f"{IDENTITY}/v1/flows/{flow}")).json()
        assert done["status"] == "done", done
        return await self.finish(done["redirect"], verifier, state)

    async def web(
        self, method: str, path: str, *, who: Session, biz: str | None = None, **kwargs: Any
    ) -> httpx.Response:
        headers = {"Authorization": f"Bearer {who.token}"}
        if biz:
            headers["X-Resana-Org"] = biz
        response = await self.http.request(
            method, f"http://api.test{path}", headers=headers, **kwargs
        )
        await self.pump()
        return response


def buttons(message: dict[str, Any]) -> list[dict[str, str]]:
    return [b for row in message.get("buttons") or [] for b in row]


def button(messages: list[dict[str, Any]], prefix: str) -> str:
    for message in reversed(messages):
        for b in buttons(message):
            if b.get("data", "").startswith(prefix):
                return b["data"]
    raise AssertionError(f"no button {prefix!r} in {[m['text'] for m in messages]}")


def texts(messages: list[dict[str, Any]]) -> str:
    return "\n".join(m["text"] for m in messages)


@pytest.fixture
async def stack(databases: tuple[str, str]) -> AsyncIterator[Stack]:
    api_url, identity_url = databases
    bots, outside, speech = BotApi(), Outside(), Speech()
    async with AsyncExitStack() as exits:
        router = exits.enter_context(respx.mock(assert_all_called=False, using="httpx"))
        bots.install(router)
        outside.install(router, identity=False)
        for name in ("identity", "api", "agent", "chat", "sourcing"):
            router.route(host=f"{name}.test").pass_through()
        router.route(host="openrouter.ai").pass_through()
        if os.environ.get("NIROO_TEST_PERSIAN_OGG"):
            router.post("http://127.0.0.1:27384/v1/audio/transcriptions").pass_through()
        router.post(f"{SPEECH}/v1/audio/transcriptions").mock(side_effect=speech)
        apps: dict[str, Any] = {}
        mounts = {
            f"http://{name}.test": httpx.ASGITransport(app=_Lazy(apps, name))
            for name in ("identity", "api", "agent", "chat", "sourcing")
        }
        http = await exits.enter_async_context(httpx.AsyncClient(mounts=mounts, timeout=60))
        apps["identity"] = create_identity(
            IdentitySettings(
                env="dev",
                database_url=identity_url,
                issuer=IDENTITY,
                public_url=WEB,
                redis_url="memory://",
                web_redirect_uris=[CALLBACK],
                web_client_secret=WEB_SECRET,
                login_url=f"{WEB}/login",
                dev_codes=True,
                telegram_bot=bots.username,
                bale_bot=bots.username,
            )
        )
        await exits.enter_async_context(LifespanManager(apps["identity"]))

        def verifier() -> TokenVerifier:
            return TokenVerifier(jwks_url=COMMON["oidc_jwks_url"], issuer=IDENTITY, http=http)

        bus = MemoryBus()
        api_rt = build_api(
            ApiSettings(
                **COMMON,
                database_url=api_url,
                web_url=WEB,
                api_public_url=f"{WEB}/api",
                chat_public_url=f"{WEB}/chat",
                run_relay=False,
                run_consumers=False,
                captcha_difficulty=4,
                zarinpal_merchant_id="1344b5d4-0048-11e8-94db-005056a205be",
                bale_bot=bots.username,
                telegram_bot=bots.username,
            ),
            http=http,
            kv=MemoryKV(),
            publisher=bus,
            verifier=verifier(),
        )
        exits.push_async_callback(api_rt.sessionmaker.kw["bind"].dispose)
        agent_rt = build_agent(
            AgentSettings(
                **COMMON,
                web_url=WEB,
                run_scheduler=False,
                run_consumers=False,
                respect_quiet_hours=False,
            ),
            http=http,
            kv=MemoryKV(),
            verifier=verifier(),
        )
        chat_rt = build_chat(
            ChatSettings(
                **COMMON,
                web_url=WEB,
                identity_internal_url=IDENTITY,
                process_inline=True,
                poll_timeout_seconds=0.2,
                bot_mode="off",
                webhook_secret=HOOK,
                telegram_token=BOT_TOKENS["telegram"],
                bale_token=BOT_TOKENS["bale"],
                kavenegar_api_key="system-kavenegar",
                speech_url=SPEECH,
            ),
            http=http,
            verifier=verifier(),
        )
        sourcing_rt = build_sourcing(
            SourcingSettings(**COMMON, web_url=WEB, storage="memory", run_consumers=False),
            http=http,
            storage=MemoryStorage(),
            verifier=verifier(),
        )
        apps["api"] = create_api(api_rt.settings, runtime=api_rt)
        apps["agent"] = create_agent(agent_rt.settings, runtime=agent_rt)
        apps["chat"] = create_chat(chat_rt.settings, runtime=chat_rt)
        apps["sourcing"] = create_sourcing(sourcing_rt.settings, runtime=sourcing_rt)
        for name in ("api", "agent", "chat", "sourcing"):
            await exits.enter_async_context(LifespanManager(apps[name]))
        agent_handler = agent_consumers.handler(agent_rt)
        sourcing_handler = publishing.handler(sourcing_rt)
        routes: dict[str, list[Handler]] = {
            "niroo-int.outbound": [agent_handler],
            "niroo-int.session": [agent_handler],
            "niroo.job": [sourcing_handler],
            "niroo.hire": [sourcing_handler],
        }
        yield Stack(
            http,
            bots,
            outside,
            speech,
            api_rt,
            agent_rt,
            chat_rt,
            sourcing_rt,
            bus,
            verifier(),
            routes,
        )


class _Lazy:
    def __init__(self, apps: dict[str, Any], name: str) -> None:
        self.apps = apps
        self.name = name

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        await self.apps[self.name](scope, receive, send)
