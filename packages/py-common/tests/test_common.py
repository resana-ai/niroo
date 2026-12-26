import hashlib
import hmac
import json
from datetime import UTC, datetime
from typing import Annotated
from urllib.parse import quote

import httpx
import pytest
import respx
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from hypothesis import given
from hypothesis import strategies as st
from pydantic import BaseModel

from niroo_common import events, ids, kv, pagination, signing
from niroo_common.bus import MemoryBus
from niroo_common.health import health_router
from niroo_common.integrations.documents import fix_rtl_digits
from niroo_common.platform import (
    PlatformClient,
    PlatformError,
    PlatformUnavailable,
    ServiceClient,
    TokenProvider,
)
from niroo_common.problems import Problem, install_problem_handlers
from niroo_common.security import (
    ActorType,
    Principal,
    TokenVerifier,
    require_scope,
    require_service,
)
from niroo_common.telemetry import setup_telemetry
from niroo_common.testing import KeyRing

KEYS = KeyRing()


def test_ids() -> None:
    a, b = ids.new_id("hire"), ids.new_id("hire")
    assert a.startswith("hire_")
    assert len(a) == len("hire_") + 26
    assert a < b
    assert len(ids.short_code()) == 6
    assert len(ids.secret_token()) >= 32


@given(
    st.datetimes(timezones=st.just(UTC)),
    st.text(alphabet="0123456789ABCDEFGHJKMNPQRSTVWXYZ", min_size=26, max_size=26),
)
def test_cursor_round_trip(created_at: datetime, row_id: str) -> None:
    assert pagination.decode_cursor(pagination.encode_cursor(created_at, row_id)) == (
        created_at,
        row_id,
    )


def test_bad_cursor() -> None:
    with pytest.raises(Problem):
        pagination.decode_cursor("not-a-cursor!!")


class Item(BaseModel):
    name: str


def _app() -> FastAPI:
    app = FastAPI()
    app.state.verifier = KEYS.verifier()
    app.state.audience = "niroo"
    app.state.internal_audience = "niroo-internal"
    install_problem_handlers(app)
    setup_telemetry(app, service="test", endpoint=None)
    app.include_router(health_router())

    @app.get("/boom")
    async def boom() -> None:
        raise Problem(403, "requires-human", "agent token", draft_id="pa_1")

    @app.post("/items")
    async def create(item: Item) -> Item:
        return item

    @app.get("/me")
    async def me(
        principal: Annotated[Principal, Depends(require_scope("niroo.hires:read"))],
    ) -> dict[str, str]:
        return {"sub": principal.sub, "actor": principal.actor.value, "org": principal.org_id or ""}

    @app.get("/internal")
    async def internal(
        principal: Annotated[Principal, Depends(require_service("niroo-agent"))],
    ) -> dict[str, str]:
        return {"client": principal.client_id or ""}

    @app.get("/limited")
    async def limited() -> None:
        raise Problem(429, "rate-limited", retry_after=30)

    @app.get("/persian")
    async def persian() -> None:
        raise Problem(409, "availability-required", "اول ساعت‌ها را بگویید")

    @app.get("/both")
    async def both() -> None:
        raise Problem(409, "conflict", "قبلاً انجام شد", detail_en="Already done earlier")

    @app.get("/english")
    async def english() -> None:
        raise Problem(409, "slot-unavailable", "Someone just booked that time")

    return app


def test_problem_details() -> None:
    client = TestClient(_app())
    response = client.get("/boom")
    assert response.status_code == 403
    assert response.headers["content-type"] == "application/problem+json"
    body = response.json()
    assert body["type"] == "https://niroo.resana.ai/problems/requires-human"
    assert body["code"] == "NIROO_REQUIRES_HUMAN"
    assert body["title"] == "Only the business owner can take this decision"
    assert body["detail"] == "agent token"
    assert body["draft_id"] == "pa_1"
    persian_title = client.get("/boom", headers={"Accept-Language": "fa-IR"}).json()
    assert persian_title["title"] == "این تصمیم فقط با صاحب کار است"
    persian = client.get("/persian").json()
    assert persian["detail"] is None
    assert persian["title"] == "Set interview hours first"
    farsi = client.get("/persian", headers={"Accept-Language": "fa"}).json()
    assert farsi["detail"] == "اول ساعت‌ها را بگویید"
    both = client.get("/both", headers={"Accept-Language": "en-US"}).json()
    assert both["detail"] == "Already done earlier"
    assert "detail_en" not in both
    assert client.get("/both", headers={"Accept-Language": "fa"}).json()["detail"] == (
        "قبلاً انجام شد"
    )
    english = client.get("/english").json()
    assert english["title"] == "This time slot is no longer available"
    assert english["detail"] == "Someone just booked that time"
    invalid = client.post("/items", json={})
    assert invalid.status_code == 422
    assert invalid.json()["code"] == "NIROO_VALIDATION_ERROR"
    assert client.get("/nope").json()["code"] == "NIROO_NOT_FOUND"
    limited = client.get("/limited")
    assert limited.headers["retry-after"] == "30"


def test_auth_dependencies() -> None:
    client = TestClient(_app())
    assert client.get("/me").status_code == 401
    assert (
        client.get("/me", headers={"Authorization": "Bearer junk"}).json()["code"]
        == "NIROO_INVALID_TOKEN"
    )
    ok = client.get(
        "/me", headers={"Authorization": f"Bearer {KEYS.user()}", "X-Resana-Org": "biz_1"}
    )
    assert ok.json() == {"sub": "usr_owner", "actor": "user", "org": "biz_1"}
    no_scope = client.get("/me", headers={"Authorization": f"Bearer {KEYS.user(scope='other')}"})
    assert no_scope.status_code == 403
    assert no_scope.json()["required_scope"] == "niroo.hires:read"
    wrong_audience = client.get(
        "/me", headers={"Authorization": f"Bearer {KEYS.service('niroo-agent')}"}
    )
    assert wrong_audience.status_code == 401
    internal = client.get(
        "/internal",
        headers={"Authorization": f"Bearer {KEYS.service('niroo-agent', actor='agent')}"},
    )
    assert internal.json() == {"client": "niroo-agent"}
    other = client.get(
        "/internal", headers={"Authorization": f"Bearer {KEYS.service('niroo-chat')}"}
    )
    assert other.status_code == 403
    user_internal = client.get(
        "/internal",
        headers={"Authorization": f"Bearer {KEYS.token('usr_1', audience='niroo-internal')}"},
    )
    assert user_internal.status_code == 403
    assert client.get("/internal").status_code == 401
    expired = client.get("/me", headers={"Authorization": f"Bearer {KEYS.user(ttl=-10)}"})
    assert expired.status_code == 401


def test_health_and_metrics() -> None:
    client = TestClient(_app())
    assert client.get("/livez").json() == {"status": "ok"}
    assert client.get("/readyz").json() == {"status": "ok"}
    client.get("/boom")
    metrics = client.get("/metrics").text
    assert "http_server_request_duration_seconds" in metrics

    async def broken(_: object) -> None:
        raise RuntimeError

    app = FastAPI()
    app.include_router(health_router(broken))
    assert TestClient(app).get("/readyz").status_code == 503
    app.state.draining = True
    assert TestClient(app).get("/readyz").json() == {"status": "draining"}


def test_principal_helpers() -> None:
    principal = Principal("usr_1", ActorType.AGENT, frozenset({"a"}))
    assert not principal.human
    assert principal.has("a")


@respx.mock
async def test_verifier_fetches_jwks() -> None:
    from jwt.algorithms import RSAAlgorithm

    jwk = json.loads(RSAAlgorithm.to_jwk(KEYS.private.public_key()))
    jwk["kid"] = KEYS.kid
    route = respx.get("http://identity.test/jwks").mock(
        return_value=httpx.Response(200, json={"keys": [jwk]})
    )
    verifier = TokenVerifier(jwks_url="http://identity.test/jwks", issuer="http://identity.test")
    claims = await verifier.verify(KEYS.user(), audience="niroo")
    assert claims["sub"] == "usr_owner"
    await verifier.verify(KEYS.user(), audience="niroo")
    assert route.call_count == 1
    respx.get("http://identity.test/jwks").mock(side_effect=httpx.ConnectError("down"))
    with pytest.raises(Problem) as error:
        await verifier.verify(_foreign_token(), audience="niroo")
    assert error.value.status in {401, 503}


def _foreign_token() -> str:
    other = KeyRing(kid="other")
    return other.user()


def test_events() -> None:
    event = events.CloudEvent(
        "niroo.hire.started",
        "//niroo.resana.ai/api",
        "hire_1",
        {"hire_id": "hire_1"},
        tenant_id="biz_1",
    )
    assert event.topic == "niroo.hire"
    decoded = events.CloudEvent.from_bytes(event.to_bytes())
    assert decoded.id == event.id
    assert decoded.tenant_id == "biz_1"
    assert decoded.to_dict()["specversion"] == "1.0"
    assert events.topic_for("niroo.int.session.completed") == "niroo-int.session"
    assert events.topic_for("core.approval.decided") == "core.approval"
    assert "niroo.hire.completed" in events.PUBLIC_TYPES


async def test_memory_bus() -> None:
    bus = MemoryBus()
    seen: list[str] = []

    async def handler(event: events.CloudEvent) -> None:
        seen.append(event.type)

    bus.subscribe("niroo.hire", handler)
    event = events.CloudEvent("niroo.hire.started", "s", "hire_1", {})
    await bus.publish(event.topic, "hire_1", event.to_bytes())
    assert seen == ["niroo.hire.started"]
    assert len(bus.events("niroo.hire.started")) == 1
    assert bus.events("other") == []


async def test_kv_helpers() -> None:
    store = kv.MemoryKV()
    assert await kv.first_time(store, "upd:bale:1")
    assert not await kv.first_time(store, "upd:bale:1")
    limited = [await kv.hit_rate_limit(store, "conv", 2) for _ in range(3)]
    assert [x[0] for x in limited] == [False, False, True]
    async with kv.lock(store, "conv:1") as got:
        assert got
        async with kv.lock(store, "conv:1", wait=0.1) as second:
            assert not second
    await kv.remember_response(store, "k", "h", 201, b'{"a":1}')
    recalled = await kv.recall_response(store, "k")
    assert recalled == {"hash": "h", "status": 201, "body": '{"a":1}'}
    assert await kv.recall_response(store, "missing") is None
    await store.set("ttl", "x", ex=-1)
    assert await store.get("ttl") is None
    await store.expire("nothing", 5)
    assert kv.body_hash(b"x") == kv.body_hash(b"x")


def test_signing() -> None:
    header = signing.sign(b"body", "secret", timestamp=1000)
    assert signing.verify(b"body", header, "secret", now=1100)
    assert not signing.verify(b"other", header, "secret", now=1100)
    assert not signing.verify(b"body", header, "secret", now=5000)
    assert not signing.verify(b"body", None, "secret")
    assert not signing.verify(b"body", "garbage", "secret")


def test_mini_app_launch_data_is_checked_against_the_bot_token() -> None:
    token = "123456:ABC-test-bot"
    user = json.dumps({"id": 777, "first_name": "Reza"}, separators=(",", ":"))
    fields = {"auth_date": "1000", "query_id": "AAH", "user": user}
    check = "\n".join(f"{k}={fields[k]}" for k in sorted(fields))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    expected = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    init_data = "&".join(f"{k}={quote(v)}" for k, v in fields.items()) + f"&hash={expected}"
    assert signing.verify_web_app(init_data, token, max_age=3600, now=1500) == {
        **fields,
        "hash": expected,
    }
    signed = signing.sign_web_app(fields, token)
    assert signing.verify_web_app(signed, token, max_age=3600, now=1500) is not None
    assert signing.verify_web_app(signed, "999:other", max_age=3600, now=1500) is None
    assert signing.verify_web_app(signed, token, max_age=3600, now=5000) is None
    assert signing.verify_web_app(signed, token, max_age=3600, now=900) is None
    tampered = signed.replace("Reza", "Mina")
    assert signing.verify_web_app(tampered, token, max_age=3600, now=1500) is None
    assert signing.verify_web_app("user=x", token, max_age=3600, now=1500) is None
    undated = signing.sign_web_app({"user": user}, token)
    assert signing.verify_web_app(undated, token, max_age=3600, now=1500) is None


@respx.mock
async def test_platform_client() -> None:
    respx.post("http://core.test/oauth/token").mock(
        return_value=httpx.Response(200, json={"access_token": "svc", "expires_in": 300})
    )
    respx.post("http://core.test/platform/v1/messages").mock(
        return_value=httpx.Response(201, json={"id": "msg_1", "status": "queued"})
    )
    flaky = respx.get("http://core.test/platform/v1/entitlements").mock(
        side_effect=[httpx.Response(503), httpx.Response(200, json={"plan": "free"})]
    )
    respx.post("http://core.test/platform/v1/approvals").mock(
        return_value=httpx.Response(409, json={"code": "dup"})
    )
    async with httpx.AsyncClient() as http:
        tokens = TokenProvider(
            token_url="http://core.test/oauth/token",
            client_id="niroo",
            client_secret="s",
            http=http,
        )
        platform = PlatformClient(
            base_url="http://core.test/platform/v1",
            tokens=tokens,
            audience="resana-platform",
            http=http,
        )
        sent = await platform.send_message(channel="bale", to="chat_1", text="سلام", key="m1")
        assert sent["id"] == "msg_1"
        assert (await platform.entitlements("biz_1")) == {"plan": "free"}
        assert flaky.call_count == 2
        with pytest.raises(PlatformError) as error:
            await platform.create_approval(
                subject="hire_1",
                action="publish",
                action_class="outward",
                summary="x",
                payload={},
                tenant="biz_1",
                key="k",
            )
        assert error.value.status == 409
        assert await tokens.token("resana-platform") == "svc"


@respx.mock
async def test_service_client_unavailable() -> None:
    respx.get("http://svc.test/x").mock(side_effect=httpx.ConnectError("down"))
    respx.post("http://core.test/oauth/token").mock(return_value=httpx.Response(500, text="boom"))
    async with httpx.AsyncClient() as http:
        tokens = TokenProvider(
            token_url="http://core.test/oauth/token",
            client_id="niroo",
            client_secret="s",
            http=http,
        )
        client = ServiceClient(
            base_url="http://svc.test", tokens=tokens, audience="x", http=http, retries=1
        )
        with pytest.raises(PlatformUnavailable):
            await client.request("GET", "/x", bearer="t")
        # A token outage is retryable. The upstream service has not rejected the operation.
        with pytest.raises(PlatformUnavailable, match="token endpoint answered 500"):
            await tokens.token("x")


def test_chat_tickets_are_signed_and_expire() -> None:
    from niroo_common import tickets

    ticket = tickets.issue(
        "s3cret",
        conversation="cand:1",
        party="candidate",
        business_id="biz_1",
        subject="cand_1",
        now=100,
    )
    read = tickets.read("s3cret", ticket, now=200)
    assert read.conversation == "cand:1"
    assert read.party == "candidate"
    with pytest.raises(tickets.TicketError):
        tickets.read("other", ticket, now=200)
    with pytest.raises(tickets.TicketError):
        tickets.read("s3cret", ticket, now=100 + 901)
    with pytest.raises(tickets.TicketError):
        tickets.read("s3cret", ticket.replace(".", ".x"), now=200)


def test_reversed_persian_digit_runs_are_restored() -> None:
    visual = "متولد ۵۷۳۱\nباریستا — ۰۰۴۱ تا ۳۰۴۱\nPhone 0912"
    assert fix_rtl_digits(visual) == "متولد ۱۳۷۵\nباریستا — ۱۴۰۰ تا ۱۴۰۳\nPhone 0912"
    logical = "باریستا — ۱۴۰۰ تا ۱۴۰۳، ۱۲ نفر"
    assert fix_rtl_digits(logical) == logical


@respx.mock
async def test_the_business_bot_is_reached_through_the_hub() -> None:
    respx.post("http://core.test/oauth/token").mock(
        return_value=httpx.Response(200, json={"access_token": "svc", "expires_in": 300})
    )
    action = "http://core.test/platform/v1/integrations/providers/telegram/actions/send_message"
    sent = respx.post(action).mock(
        side_effect=[
            httpx.Response(200, json={"result": {"message_id": "77", "chat_id": "@cafe"}}),
            httpx.Response(404, json={"code": "CORE_NO_CONNECTION"}),
            httpx.Response(409, json={"code": "CORE_CONNECTION_INACTIVE"}),
            httpx.Response(422, json={"code": "CORE_PROVIDER_REJECTED"}),
        ]
    )
    listed = respx.get("http://core.test/platform/v1/integrations/connections").mock(
        return_value=httpx.Response(
            200,
            json={
                "items": [
                    {"provider": "telegram", "status": "active", "legacy": False},
                    {"provider": "bale", "status": "expired", "legacy": False},
                    {"provider": "eitaa", "status": "active", "legacy": True},
                    {"provider": "slack", "status": "active", "legacy": False},
                ]
            },
        )
    )
    async with httpx.AsyncClient() as http:
        tokens = TokenProvider(
            token_url="http://core.test/oauth/token",
            client_id="niroo",
            client_secret="s",
            http=http,
        )
        platform = PlatformClient(
            base_url="http://core.test/platform/v1",
            tokens=tokens,
            audience="resana-platform",
            http=http,
        )
        call = {
            "org": "biz_1",
            "provider": "telegram",
            "action": "send_message",
            "arguments": {"text": "Barista wanted"},
        }
        assert await platform.integration_call(**call, key="pub:pub_1:posted") == {
            "message_id": "77",
            "chat_id": "@cafe",
        }
        request = sent.calls[0].request
        assert request.headers["authorization"] == "Bearer svc"
        assert request.headers["x-resana-org"] == "biz_1"
        assert request.headers["idempotency-key"] == "pub:pub_1:posted"
        assert json.loads(request.content) == {"arguments": {"text": "Barista wanted"}}
        assert await platform.integration_call(**call) is None
        assert await platform.integration_call(**call) is None
        with pytest.raises(PlatformError) as refused:
            await platform.integration_call(**call)
        assert refused.value.status == 422
        assert await platform.hub_providers("biz_1") == {"telegram", "slack"}
        assert listed.calls[0].request.headers["x-resana-org"] == "biz_1"

        older = respx.post("http://core.test/platform/v1/connectors/bale/remove").mock(
            return_value=httpx.Response(200, json={"status": "removed"})
        )
        assert await platform.connector(
            "bale", "remove", {"external_ref": "post_1"}, org="biz_1", key="pub:pub_1:removed"
        ) == {"status": "removed"}
        assert older.calls[0].request.headers["x-resana-org"] == "biz_1"
        assert older.calls[0].request.headers["idempotency-key"] == "pub:pub_1:removed"


def test_a_core_agent_token_is_an_agent_for_its_companies_and_product() -> None:
    from niroo_common.security import ActorType, principal_from_claims

    core = principal_from_claims(
        {
            "sub": "usr_core_1",
            "resana_actor": "agent",
            "agent_id": "companion",
            "act": {"sub": "companion"},
            "product": "niroo",
            "orgs": ["org_a"],
            "scope": "niroo.hires:read niroo.candidates:write",
            "azp": "resana-copilot",
        },
        "org_a",
    )
    assert (core.actor, core.agent, core.product, core.orgs) == (
        ActorType.AGENT,
        "companion",
        "niroo",
        ("org_a",),
    )
    assert core.has("niroo.candidates:write")
    delegated = principal_from_claims({"sub": "usr_2", "act": {"sub": "copilot"}})
    assert (delegated.actor, delegated.agent) == (ActorType.AGENT, "copilot")
    person = principal_from_claims(
        {"sub": "usr_3", "resana_actor": "user", "orgs": [{"id": "org_b", "role": "owner"}]}
    )
    assert (person.actor, person.orgs, person.agent) == (ActorType.USER, ("org_b",), None)
    own = principal_from_claims({"sub": "usr_4", "resana:actor": "service"})
    assert (own.actor, own.orgs, own.product) == (ActorType.SERVICE, (), None)


@respx.mock
async def test_on_the_stack_core_calls_use_cores_token_endpoint_and_client() -> None:
    from pydantic import SecretStr

    from niroo_common.platform import build_clients
    from niroo_common.settings import ServiceSettings

    core_token = respx.post("http://core.test/oauth/token").mock(
        return_value=httpx.Response(200, json={"access_token": "core", "expires_in": 300})
    )
    own_token = respx.post("http://identity.test/oauth/token").mock(
        return_value=httpx.Response(200, json={"access_token": "own", "expires_in": 300})
    )
    listed = respx.get("http://core.test/platform/v1/integrations/connections").mock(
        return_value=httpx.Response(200, json={"items": []})
    )
    settings = ServiceSettings(
        _env_file=None,
        oauth_endpoint="http://identity.test/oauth/token",
        client_id="niroo-sourcing",
        platform_api_url="http://core.test/platform/v1",
        platform_token_url="http://core.test/oauth/token",
        platform_client_id="niroo-api",
        platform_client_secret=SecretStr("core-secret"),
    )
    async with httpx.AsyncClient() as http:
        tokens, platform = build_clients(settings, http)
        assert await platform.hub_providers("org_1") == set()
        assert listed.calls[0].request.headers["authorization"] == "Bearer core"
        assert "client_id=niroo-api" in core_token.calls[0].request.content.decode()
        assert await tokens.token("niroo-internal") == "own"
        assert own_token.call_count == 1
