from collections.abc import AsyncIterator, Iterator
from dataclasses import dataclass, field
from typing import Any

import httpx
import pytest
import respx
from asgi_lifespan import LifespanManager

from niroo_chat.main import build_runtime, create_app
from niroo_chat.runtime import Runtime
from niroo_chat.settings import Settings
from niroo_testkit import BOT_TOKENS, IDENTITY, KEYS, BotApi, Outside, bot_update

API = "http://api.test/internal/v1"
AGENT = "http://agent.test/internal/v1"
SPEECH = "http://speech.test"
HOOK = "unit-webhook-secret"
SECRET = "unit-secret"
TICKETS = "unit-ticket-secret"


def settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "oauth_endpoint": f"{IDENTITY}/oauth/token",
        "oidc_issuer": IDENTITY,
        "redis_url": "memory://",
        "api_internal_url": "http://api.test",
        "agent_internal_url": "http://agent.test",
        "identity_internal_url": IDENTITY,
        "web_url": "http://niroo.test",
        "comms_webhook_secret": SECRET,
        "chat_ticket_secret": TICKETS,
        "process_inline": True,
        "rate_limit_per_minute": 5,
        "poll_timeout_seconds": 0.3,
        "bot_mode": "off",
        "webhook_secret": HOOK,
        "telegram_token": BOT_TOKENS["telegram"],
        "bale_token": BOT_TOKENS["bale"],
        "kavenegar_api_key": "kavenegar-test-key",
        "kavenegar_otp_template": "niroo-otp",
        "speech_url": SPEECH,
        **overrides,
    }
    return Settings.model_validate(values)


@dataclass
class World:
    router: respx.MockRouter
    bots: BotApi = field(default_factory=BotApi)
    outside: Outside = field(default_factory=Outside)
    heard: list[dict[str, Any]] = field(default_factory=list)

    def owner(self, chat_ref: str = "77") -> None:
        del chat_ref
        self.router.get(f"{API}/channel-links").mock(
            return_value=httpx.Response(
                200,
                json={
                    "user_id": "usr_1",
                    "display_name": "Mr Rezaei",
                    "businesses": [{"id": "biz_1", "name": "Naranj Café", "role": "owner"}],
                },
            )
        )

    def stranger(self) -> None:
        self.router.get(f"{API}/channel-links").mock(
            return_value=httpx.Response(404, json={"code": "NIROO_NOT_FOUND"})
        )

    def _speech(self, request: httpx.Request) -> httpx.Response:
        self.heard.append(
            {
                "size": len(request.content),
                "language": b'name="language"' in request.content,
            }
        )
        return httpx.Response(200, json={"text": "I need a barista for the evenings"})


@pytest.fixture
def world() -> Iterator[World]:
    with respx.mock(assert_all_called=False) as router:
        state = World(router)
        state.bots.install(router)
        state.outside.install(router)
        router.post(f"{SPEECH}/v1/audio/transcriptions").mock(side_effect=state._speech)
        router.route(host="chat.test").pass_through()
        yield state


@pytest.fixture
async def runtime(world: World) -> AsyncIterator[Runtime]:
    del world
    async with httpx.AsyncClient() as http:
        yield build_runtime(settings(), http=http, verifier=KEYS.verifier())


@pytest.fixture
async def client(runtime: Runtime) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(runtime.settings, runtime=runtime)
    async with (
        LifespanManager(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://chat.test"
        ) as http,
    ):
        yield http


async def send(client: httpx.AsyncClient, platform: str, update: dict[str, Any]) -> httpx.Response:
    headers = {"X-Telegram-Bot-Api-Secret-Token": HOOK} if platform == "telegram" else {}
    return await client.post(f"/webhooks/{platform}/{HOOK}", json=update, headers=headers)


__all__ = ["bot_update"]
