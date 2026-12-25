import hashlib
import json
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any

import httpx
import jwt
import pytest
import respx
from asgi_lifespan import LifespanManager

from niroo_chat import core
from niroo_chat.main import build_runtime, create_app
from niroo_common.testing import ISSUER, KeyRing
from niroo_testkit import KEYS, CoreMock, bot_update

from .conftest import AGENT, API, settings

BOT = "bot:niroo:bale"
OTHER = KeyRing()


@dataclass
class Stage:
    http: httpx.AsyncClient
    core: CoreMock
    router: respx.MockRouter

    def stranger(self) -> None:
        self.router.get(f"{API}/channel-links").mock(
            return_value=httpx.Response(404, json={"code": "NIROO_NOT_FOUND"})
        )

    def owner(self, org_id: str | None = "org_1") -> None:
        self.router.get(f"{API}/channel-links").mock(
            return_value=httpx.Response(
                200,
                json={
                    "user_id": "usr_1",
                    "display_name": "Mr Rezaei",
                    "businesses": [
                        {"id": "biz_1", "name": "Naranj Café", "role": "owner", "org_id": org_id}
                    ],
                },
            )
        )

    def agent(self, text: str = "Hi!") -> respx.Route:
        return self.router.post(f"{AGENT}/turns").mock(
            return_value=httpx.Response(
                200, json={"messages": [{"text": text, "buttons": []}], "context": {}}
            )
        )

    async def post(self, signed: tuple[bytes, dict[str, str]]) -> httpx.Response:
        raw, headers = signed
        return await self.http.post("/hooks/messenger", content=raw, headers=headers)


@pytest.fixture
async def stage(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[Stage]:
    monkeypatch.setattr(core, "REPLY_WAITS", (0.0, 0.0, 0.0))
    monkeypatch.setattr(core, "PRESS_WAITS", (0.0, 0.0))
    with respx.mock(assert_all_called=False) as router:
        mock = CoreMock()
        mock.install(router)
        router.route(host="chat.test").pass_through()
        async with httpx.AsyncClient() as outside:
            rt = build_runtime(
                settings(
                    platform="resana",
                    platform_api_url="http://core.test/platform/v1",
                    oauth_endpoint="http://core.test/oauth/token",
                    telegram_token=None,
                    bale_token=None,
                ),
                http=outside,
                verifier=KEYS.verifier(),
            )
            app = create_app(rt.settings, runtime=rt)
            async with (
                LifespanManager(app),
                httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=app), base_url="http://chat.test"
                ) as http,
            ):
                yield Stage(http, mock, router)


def delivery(update: dict[str, Any], **changes: Any) -> dict[str, Any]:
    return {
        "type": "update",
        "id": f"mupd_{update['update_id']}",
        "connection_id": BOT,
        "org_id": None,
        "provider": "bale",
        "update_id": update["update_id"],
        "update": update,
        **changes,
    }


def signed(
    body: dict[str, Any], *, ring: KeyRing = KEYS, typ: str = "resana-hook+jwt", **changes: Any
) -> tuple[bytes, dict[str, str]]:
    raw = json.dumps(body, ensure_ascii=False).encode()
    now = int(time.time())
    claims = {
        "iss": ISSUER,
        "iat": now,
        "exp": now + 60,
        "sub": "resana-core",
        "aud": "niroo",
        "token_type": "messenger_update",
        "purpose": "messenger.update",
        "type": body["type"],
        "org_id": body.get("org_id"),
        "delivery_id": body["id"],
        "connection_id": body.get("connection_id"),
        "update_id": body.get("update_id"),
        "body_sha256": hashlib.sha256(raw).hexdigest(),
        "jti": "rt_1",
        **changes,
    }
    token = jwt.encode(
        claims, ring.private, algorithm="RS256", headers={"kid": ring.kid, "typ": typ}
    )
    return raw, {"Authorization": f"Bearer {token}"}


async def test_only_what_core_signed_for_niroo_is_taken(stage: Stage) -> None:
    stage.stranger()
    body = delivery(bot_update(1, 19, text="hello"))
    raw, good = signed(body)
    refused = {
        "no token": (raw, {}),
        "another key": signed(body, ring=OTHER),
        "an access token": signed(body, typ="JWT"),
        "another product": signed(body, aud="fori"),
        "expired": signed(body, exp=int(time.time()) - 60),
        "not from Core": signed(body, sub="usr_1"),
        "a changed body": (raw + b" ", good),
        "another update": signed(body, update_id=2),
        "another bot": signed(body, connection_id="bot:niroo:telegram"),
        "another company": signed(body, org_id="org_9"),
    }
    for why, request in refused.items():
        assert (await stage.post(request)).status_code == 401, why
    assert stage.core.messages == []
    assert (await stage.post((raw, good))).status_code == 200
    assert "I'm Niroo" in stage.core.sent_to("19")[0]["text"]


async def test_a_hook_token_opens_nothing_else() -> None:
    from niroo_common.problems import Problem

    _, headers = signed(delivery(bot_update(1, 19, text="hello")))
    with pytest.raises(Problem) as refused:
        await KEYS.verifier().verify(
            headers["Authorization"].removeprefix("Bearer "), audience="niroo"
        )
    assert refused.value.status == 401


async def test_a_repeated_update_is_answered_once(stage: Stage) -> None:
    stage.owner()
    agent = stage.agent()
    request = signed(delivery(bot_update(5, 77, text="status")))
    for _ in range(3):
        assert (await stage.post(request)).status_code == 200
    assert agent.call_count == 1
    assert [m["text"] for m in stage.core.sent_to("77")] == ["Hi!"]


async def test_an_unknown_company_code_is_said_plainly(stage: Stage) -> None:
    stage.router.post(f"{API}/candidates/start").mock(
        return_value=httpx.Response(404, json={"code": "NIROO_NOT_FOUND"})
    )
    await stage.post(signed(delivery(bot_update(6, 20, text="/start j_NOSUCH"))))
    assert "no longer taking" in stage.core.sent_to("20")[0]["text"]


async def test_a_bot_of_one_company_a_ping_and_a_broken_update_are_left_alone(
    stage: Stage,
) -> None:
    for body in (
        delivery(bot_update(7, 21, text="hello"), connection_id="conn_1", org_id="org_1"),
        {"type": "ping", "id": "mupd_p", "org_id": "org_1", "product": "niroo"},
        delivery({"update_id": 8, "message": {"chat": {}}}),
    ):
        assert (await stage.post(signed(body))).status_code == 200
    assert stage.core.messages == []


async def test_answers_wait_until_core_has_recorded_the_update(stage: Stage) -> None:
    stage.owner()
    stage.agent("Here is your shortlist")
    stage.core.too_early = 2
    await stage.post(signed(delivery(bot_update(9, 78, callback="menu"))))
    assert stage.core.pressed == ["cb9"]
    stage.core.too_early = 2
    await stage.post(signed(delivery(bot_update(10, 78, text="shortlist"))))
    assert stage.core.sent_to("78")[-1]["text"] == "Here is your shortlist"


async def test_a_voice_note_is_fetched_through_core(stage: Stage) -> None:
    stage.owner()
    agent = stage.agent()
    stage.core.chat_files["v1"] = b"OggS-evening-barista"
    stage.core.transcripts["evening-barista"] = "I need a barista for the evenings"
    await stage.post(signed(delivery(bot_update(11, 79, voice=("v1", 12)))))
    turn = json.loads(agent.calls[0].request.content)
    assert (turn["text"], turn["from_voice"]) == ("I need a barista for the evenings", True)


async def test_a_file_needs_a_linked_company(stage: Stage) -> None:
    stage.owner(org_id=None)
    agent = stage.agent()
    stage.core.chat_files["v1"] = b"OggS"
    await stage.post(signed(delivery(bot_update(12, 80, voice=("v1", 12)))))
    assert agent.call_count == 0
    assert "can't listen" in stage.core.sent_to("80")[0]["text"]


def test_buttons_and_long_texts_fit_cores_reply() -> None:
    assert core.core_buttons(
        [[{"text": "Status", "data": "menu"}, {"text": "Open", "url": "https://n.test/x"}], []]
    ) == [
        [{"text": "Status", "callback_data": "menu"}, {"text": "Open", "url": "https://n.test/x"}]
    ]
