"""Niroo on the shared Resana Core's MCP gateway (platform=resana): Niroo registers its tools
with Core at startup, and Core's gateway calls ``/mcp/`` with an agent token it signs for a
person of a Resana company (Copilot, the browser companion). Standalone Niroo registers nothing."""

import asyncio
import json
import time
from collections.abc import AsyncIterator
from typing import Any
from unittest.mock import AsyncMock

import httpx
import jwt
import pytest
from asgi_lifespan import LifespanManager
from cryptography.hazmat.primitives.asymmetric import rsa

from niroo_api import core_registration
from niroo_api.db import tenant_session
from niroo_api.main import build_runtime, create_app
from niroo_api.mcp import CLASSES, SCOPES
from niroo_api.models import Business, Candidate, PendingAction
from niroo_api.runtime import Runtime
from niroo_common.bus import MemoryBus
from niroo_common.kv import MemoryKV
from niroo_common.security import TokenVerifier
from niroo_testkit import KEYS

from ..conftest import Flow, Siblings, service_headers, settings_for

pytestmark = pytest.mark.integration

CORE_HOST = "http://core.test"
CORE = f"{CORE_HOST}/platform/v1"
ORG = "org_naranj"
CORE_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def core_token(sub: str, *, org: str = ORG, product: str = "niroo", **extra: Any) -> str:
    """A token as Core's MCP gateway signs it (mcp_gateway.agent_token)."""
    now = int(time.time())
    claims = {
        "iss": CORE_HOST,
        "iat": now,
        "nbf": now,
        "exp": now + 120,
        "sub": sub,
        "aud": [product, "resana"],
        "azp": "resana-copilot",
        "client_id": "resana-copilot",
        "resana_actor": "agent",
        "agent_id": "companion",
        "act": {"sub": "companion"},
        "product": product,
        "scope": " ".join(sorted(set(SCOPES.values()))),
        "orgs": [org],
        "name": "Nasrin Owner",
        "email": "owner@example.com",
        "jti": f"agt_{now}",
        **extra,
    }
    return jwt.encode(claims, CORE_KEY, algorithm="RS256", headers={"kid": "core-key"})


def core_verifier() -> TokenVerifier:
    return TokenVerifier(
        jwks_url=f"{CORE_HOST}/.well-known/jwks.json",
        issuer=CORE_HOST,
        static_keys={"core-key": CORE_KEY.public_key()},
    )


@pytest.fixture
async def stack(database_url: str, siblings: Siblings) -> AsyncIterator[Flow]:
    assert siblings.router is not None
    siblings.router.route(host="core.test").mock(
        return_value=httpx.Response(404, json={"code": "CORE_NOT_FOUND"})
    )
    on_stack = settings_for(database_url).model_copy(
        update={
            "platform": "resana",
            "platform_api_url": CORE,
            "client_id": "niroo-api",
            "core_register": False,
            "gateway_base_url": "http://niroo-api.internal:8001",
        }
    )
    async with httpx.AsyncClient() as http:
        rt: Runtime = build_runtime(
            on_stack,
            http=http,
            kv=MemoryKV(),
            publisher=MemoryBus(),
            verifier=KEYS.verifier(),
            core_verifier=core_verifier(),
        )
        app = create_app(on_stack, runtime=rt)
        async with (
            LifespanManager(app),
            httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c,
        ):
            yield Flow(c, rt, siblings)


async def gateway(
    stack: Flow, token: str, tool: str, org: str = ORG, **arguments: Any
) -> dict[str, Any]:
    """The JSON-RPC call Core's gateway makes (mcp_gateway._rpc)."""
    response = await stack.http.post(
        "/mcp/",
        json={
            "jsonrpc": "2.0",
            "id": "rpc_1",
            "method": "tools/call",
            "params": {"name": tool, "arguments": arguments},
        },
        headers={
            "Authorization": f"Bearer {token}",
            "X-Resana-Org": org,
            "Accept": "application/json, text/event-stream",
            "MCP-Protocol-Version": "2025-06-18",
        },
    )
    assert response.status_code == 200, response.text
    result = response.json()["result"]
    content = result.get("structuredContent") or json.loads(result["content"][0]["text"])
    return dict(content.get("result", content))


def test_the_manifest_names_only_niroos_scopes_and_the_tools_classes() -> None:
    settings = settings_for("postgresql+asyncpg://unused/niroo").model_copy(
        update={"platform": "resana", "gateway_base_url": "http://niroo-api.internal:8001/"}
    )
    sent = core_registration.manifest(settings)
    names = [scope["name"] for scope in sent["scopes"]]
    assert all(name.startswith("niroo.") for name in names)
    assert all(scope["description_en"] and scope["description_fa"] for scope in sent["scopes"])
    assert set(sent["agent_scopes"]) == set(SCOPES.values())
    assert set(sent["agent_scopes"]) <= set(names)
    assert sent["actions"] == CLASSES
    assert sent["actions"]["publish_ad"] == "outward"
    assert sent["gateway"] == {"base_url": "http://niroo-api.internal:8001"}
    assert sent["app_url"] == "http://niroo.test"
    plain = settings_for("postgresql+asyncpg://unused/niroo")
    assert core_registration.manifest(plain)["gateway"] == {"base_url": "http://niroo.test/api"}


async def test_a_gateway_token_reaches_the_tools_for_the_linked_company(stack: Flow) -> None:
    owner = "usr_gw_owner"
    biz, headers = await stack.business(owner, orgs=[ORG])
    async with tenant_session(stack.runtime.sessionmaker, biz) as session:
        linked = await session.get(Business, biz)
        assert linked is not None
        assert linked.resana_org_id == ORG
    body = await stack.intake(headers)
    hire_id = body["hire_id"]
    approved = await stack.decide(headers, body["pending_action_id"])
    assert approved.status_code == 200, approved.text

    listed = await gateway(stack, core_token(owner), "list_hires")
    assert [h["hire_id"] for h in listed["items"]] == [hire_id]
    imported = await gateway(
        stack,
        core_token(owner),
        "import_candidate",
        hire_id=hire_id,
        candidate={"name": "Sara Mohammadi", "phone": "09121112233"},
        source={"provider": "divar", "url": "https://divar.ir/my-divar/applicants/7"},
    )
    assert imported.get("created") is True, imported
    async with tenant_session(stack.runtime.sessionmaker, biz) as session:
        person = await session.get(Candidate, imported["candidate_id"])
        assert person is not None
        assert person.source == "divar"
    asked = await gateway(
        stack,
        core_token(owner),
        "publish_ad",
        hire_id=hire_id,
        channels=[{"channel": "own_telegram"}],
    )
    assert asked["status"] == "pending_approval"
    async with tenant_session(stack.runtime.sessionmaker, biz) as session:
        card = await session.get(PendingAction, asked["approval_id"])
        assert card is not None
        assert (card.status, card.created_by) == ("pending", "agent")
    by_own_id = await gateway(stack, core_token(owner, orgs=[biz]), "list_hires", org=biz)
    assert [h["hire_id"] for h in by_own_id["items"]] == [hire_id]


async def test_a_token_for_another_product_company_or_person_is_refused(stack: Flow) -> None:
    owner = "usr_gw_refused"
    await stack.business(owner, orgs=[ORG])

    other_product = await gateway(stack, core_token(owner, product="kadr"), "list_hires")
    assert other_product["error"] == "invalid-token"
    wrong_claim = await gateway(
        stack, core_token(owner, aud=["niroo", "resana"], product="kadr"), "list_hires"
    )
    assert (wrong_claim["error"], wrong_claim["status"]) == ("forbidden", 403)
    other_org = await gateway(stack, core_token(owner, org="org_elsewhere"), "list_hires")
    assert (other_org["error"], other_org["status"]) == ("forbidden", 403)
    unknown = await gateway(
        stack, core_token(owner, org="org_elsewhere"), "list_hires", org="org_elsewhere"
    )
    assert (unknown["error"], unknown["status"]) == ("forbidden", 403)
    stranger = await gateway(stack, core_token("usr_not_a_member"), "list_hires")
    assert (stranger["error"], stranger["status"]) == ("forbidden", 403)
    narrow = await gateway(
        stack,
        core_token(owner, scope="niroo.hires:read"),
        "import_candidate",
        hire_id="hire_x",
        candidate={"name": "Sara Mohammadi"},
        source={"provider": "divar", "url": "https://divar.ir/applicants/7"},
    )
    assert (narrow["error"], narrow["status"]) == ("insufficient-scope", 403)


async def test_the_owner_links_a_business_to_a_resana_company_they_belong_to(
    stack: Flow,
) -> None:
    biz, headers = await stack.business("usr_gw_linker", orgs=["org_one", "org_two"])
    async with tenant_session(stack.runtime.sessionmaker, biz) as session:
        unlinked = await session.get(Business, biz)
        assert unlinked is not None
        assert unlinked.resana_org_id is None
    refused = await stack.http.put(
        "/v1/business/resana-org", json={"org_id": "org_three"}, headers=headers
    )
    assert refused.status_code == 403, refused.text
    done = await stack.http.put(
        "/v1/business/resana-org", json={"org_id": "org_two"}, headers=headers
    )
    assert done.status_code == 200, done.text
    assert done.json()["resana_org_id"] == "org_two"
    second, other = await stack.business("usr_gw_linker_2", name="Another Café", orgs=["org_two"])
    taken = await stack.http.put(
        "/v1/business/resana-org", json={"org_id": "org_two"}, headers=other
    )
    assert taken.status_code == 409, taken.text
    async with tenant_session(stack.runtime.sessionmaker, second) as session:
        row = await session.get(Business, second)
        assert row is not None
        assert row.resana_org_id is None


async def test_registration_puts_the_manifest_once_core_answers(
    database_url: str, siblings: Siblings
) -> None:
    router = siblings.router
    assert router is not None
    put = router.put(f"{CORE}/products/niroo").mock(
        side_effect=[
            httpx.Response(503, json={"code": "CORE_UNAVAILABLE"}),
            httpx.Response(200, json={"id": "niroo", "scopes": ["niroo.hires:read"]}),
        ]
    )
    on_stack = settings_for(database_url).model_copy(
        update={"platform": "resana", "platform_api_url": CORE, "client_id": "niroo-api"}
    )
    async with httpx.AsyncClient() as http:
        rt = build_runtime(on_stack, http=http, kv=MemoryKV(), publisher=MemoryBus())
        assert await core_registration.register_until_done(rt, attempts=3, delay=0.01)
    assert put.call_count == 2
    sent = json.loads(put.calls[-1].request.content)
    assert sent["actions"] == CLASSES
    assert put.calls[-1].request.headers["authorization"].startswith("Bearer ")


async def test_standalone_niroo_registers_nothing_and_the_stack_registers_at_startup(
    database_url: str, siblings: Siblings
) -> None:
    router = siblings.router
    assert router is not None
    put = router.put(f"{CORE}/products/niroo").mock(
        return_value=httpx.Response(200, json={"id": "niroo", "scopes": []})
    )
    alone = settings_for(database_url).model_copy(update={"platform_api_url": CORE})
    async with httpx.AsyncClient() as http:
        rt = build_runtime(alone, http=http, kv=MemoryKV(), publisher=MemoryBus())
        assert rt.core_verifier is None
        async with LifespanManager(create_app(alone, runtime=rt)):
            await asyncio.sleep(0.05)
    assert put.call_count == 0
    on_stack = alone.model_copy(update={"platform": "resana", "client_id": "niroo-api"})
    async with httpx.AsyncClient() as http:
        rt = build_runtime(on_stack, http=http, kv=MemoryKV(), publisher=MemoryBus())
        assert rt.core_verifier is not None
        assert rt.core_verifier.issuer == CORE_HOST
        async with LifespanManager(create_app(on_stack, runtime=rt)):
            for _ in range(50):
                if put.call_count:
                    break
                await asyncio.sleep(0.02)
    assert put.call_count == 1


async def test_consent_is_recorded_for_the_linked_company(
    stack: Flow, monkeypatch: pytest.MonkeyPatch
) -> None:
    grant = AsyncMock(return_value={"id": "cg_1"})
    monkeypatch.setattr(stack.runtime.platform, "grant", grant)
    biz, headers = await stack.business("usr_gw_consent", orgs=["org_consent"])
    _, code = await stack.published(headers)
    # Another test erases every record belonging to its own phone across organisations.
    applied = await stack.apply(code, "Mina Radan", phone="09121119901")
    candidate_id = applied["conversation"].split(":", 1)[1]
    answer = await stack.http.post(
        f"/internal/v1/candidates/{candidate_id}/consent",
        json={"granted": True},
        headers=service_headers("niroo-agent", biz),
    )
    assert answer.status_code == 200, answer.text
    assert grant.await_args is not None
    assert grant.await_args.kwargs["tenant"] == "org_consent"
    async with tenant_session(stack.runtime.sessionmaker, biz) as session:
        candidate = await session.get(Candidate, candidate_id)
        assert candidate is not None
        assert candidate.consent_ref == "cg_1"
