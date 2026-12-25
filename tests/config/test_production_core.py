"""Exercise the production MCP trust boundary with separate public and private origins."""

import asyncio
import json
import re
import time
from pathlib import Path

import httpx
import jwt
import pytest
import yaml
from cryptography.hazmat.primitives.asymmetric import rsa

from niroo_api.main import build_runtime
from niroo_api.mcp import tools as mcp
from niroo_api.settings import Settings
from niroo_common.kv import MemoryKV
from niroo_common.problems import Problem

PUBLIC = "https://core.example.test"
PRIVATE = "http://core:8080"


def test_production_gateway_uses_public_issuer_and_private_keys(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    compose = Path(__file__).parents[2] / "compose.production.yaml"
    env = yaml.safe_load(compose.read_text())["services"]["niroo-api"]["environment"]
    values = {
        "CORE_PUBLIC_URL": PUBLIC,
        "CORE_INTERNAL_URL": PRIVATE,
        "NIROO_PUBLIC_URL": "https://niroo.example.test",
        "NIROO_API_DATABASE_URL": "postgresql+asyncpg://localhost/niroo_test",
        "KADR_API_URL": "",
    }
    for name, raw in env.items():
        value = re.sub(
            r"\$\{(\w+):[^}]*\}", lambda m: values.get(m[1], "fixture-" + m[1]), str(raw)
        )
        monkeypatch.setenv(name, value)
    settings = Settings(_env_file=None)
    assert settings.resana
    assert settings.env == "production"
    assert settings.core_token_issuer == settings.oidc_issuer == PUBLIC
    assert settings.core_token_keys == settings.oidc_jwks_url == PRIVATE + "/.well-known/jwks.json"
    assert settings.mcp_base_url == values["NIROO_PUBLIC_URL"] + "/api"
    asyncio.run(_check_delegation(settings, monkeypatch))


async def _check_delegation(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key()))

    def keys(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == PRIVATE + "/.well-known/jwks.json"
        return httpx.Response(200, json={"keys": [{**jwk, "kid": "fixture"}]})

    def issue(product: str) -> str:
        now = int(time.time())
        return jwt.encode(
            {
                "iss": PUBLIC,
                "aud": "niroo",
                "sub": "owner",
                "iat": now,
                "exp": now + 60,
                "scope": "niroo.hires:read",
                "product": product,
                "org_id": "org_one",
                "act": {"sub": "resana-core", "agent": "copilot"},
            },
            key,
            algorithm="RS256",
            headers={"kid": "fixture"},
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(keys)) as http:
        rt = build_runtime(settings, http=http, kv=MemoryKV())
        monkeypatch.setitem(mcp._runtime, "rt", rt)
        try:
            claims, from_core = await mcp._claims(rt, issue("niroo"))
            assert from_core
            assert claims["org_id"] == "org_one"
            headers = {"Authorization": f"Bearer {issue('kadr')}"}
            with pytest.raises(Problem, match="forbidden") as error:
                async with mcp.tool_ctx(headers, "list_hires"):
                    pytest.fail("a token bound to a different product reached the tool")
            assert error.value.status == 403
            assert error.value.detail == "This token is for another Resana product."
        finally:
            await rt.sessionmaker.kw["bind"].dispose()
