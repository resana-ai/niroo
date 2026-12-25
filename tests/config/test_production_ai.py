"""Check the shipped containers and the AI-only API with no external network calls."""

import asyncio
import re
from pathlib import Path
from typing import get_args

import httpx
import pytest
import yaml
from fastapi import FastAPI

from niroo_agent.settings import Settings as AgentSettings
from niroo_api.api.v1 import ai
from niroo_api.main import build_runtime
from niroo_api.models import Business
from niroo_api.services.context import Actor, Ctx
from niroo_api.settings import Settings
from niroo_chat.settings import Settings as ChatSettings
from niroo_common.integrations.llm import FREE_ROUTER, NoModel, OpenRouter
from niroo_common.kv import MemoryKV
from niroo_common.problems import install_problem_handlers
from niroo_sourcing.settings import Settings as SourcingSettings

SERVICES = yaml.safe_load((Path(__file__).parents[2] / "compose.production.yaml").read_text())[
    "services"
]


def _load(monkeypatch: pytest.MonkeyPatch, service: str, key: str) -> None:
    env = SERVICES["niroo-" + service]["environment"]
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    values = {
        "KADR_API_URL": "",
        "OPENROUTER_API_KEY": key,
        "NIROO_API_DATABASE_URL": "postgresql+asyncpg://localhost/niroo_test",
        "CORE_PUBLIC_URL": "https://core.example.test",
        "CORE_INTERNAL_URL": "http://core:8080",
    }
    for name, raw in env.items():
        value = re.sub(
            r"\$\{(\w+):[^}]*\}", lambda m: values.get(m[1], "fixture-" + m[1]), str(raw)
        )
        monkeypatch.setenv(name, value)


@pytest.mark.parametrize("key", ["", "  ", "synthetic-key"])
def test_only_model_consumers_receive_the_optional_key(
    monkeypatch: pytest.MonkeyPatch, key: str
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "unused")
    for name, config in (
        ("api", Settings),
        ("agent", AgentSettings),
        ("sourcing", SourcingSettings),
    ):
        assert (
            SERVICES["niroo-" + name]["environment"]["OPENROUTER_API_KEY"]
            == "${OPENROUTER_API_KEY:-}"
        )
        _load(monkeypatch, name, key)
        settings = config(_env_file=None)
        assert settings.env == "production"
        assert settings.ai_mode == "openrouter"
        model = settings.language_model()
        if key.strip():
            assert isinstance(model, OpenRouter)
            assert model.preferred == [FREE_ROUTER]
        else:
            assert isinstance(model, NoModel)
            assert not model.available
    _load(monkeypatch, "chat", key)
    assert not ChatSettings(_env_file=None).language_model().available
    for name, service in SERVICES.items():
        if name not in {"niroo-api", "niroo-agent", "niroo-sourcing"}:
            assert "OPENROUTER_API_KEY" not in service.get("environment", {})


@pytest.mark.parametrize("key", ["", "synthetic-key"])
def test_ai_only_routes_fail_closed(monkeypatch: pytest.MonkeyPatch, key: str) -> None:
    asyncio.run(_check_routes(monkeypatch, key))


async def _check_routes(monkeypatch: pytest.MonkeyPatch, key: str) -> None:
    _load(monkeypatch, "api", key)
    settings = Settings(_env_file=None)
    kv = MemoryKV()

    def empty_catalog(request: httpx.Request) -> httpx.Response:
        assert key
        assert request.method == "GET"
        assert request.url.path.endswith("/models")
        return httpx.Response(200, json={"data": []})

    async with httpx.AsyncClient(transport=httpx.MockTransport(empty_catalog)) as client:
        runtime = build_runtime(settings, http=client, kv=kv)
        if isinstance(runtime.ai, OpenRouter):
            runtime.ai._http = client
        else:
            # Disabled AI should not even look for a cached answer from before a key was removed.
            monkeypatch.setattr(kv, "get", lambda *_: pytest.fail("unexpected cache read"))
        async with runtime.sessionmaker() as session:
            ctx = Ctx(session, runtime, Actor("user", "owner"), Business(id="biz_test"))
            app = FastAPI()
            install_problem_handlers(app)
            app.include_router(ai.router, prefix="/v1")
            app.dependency_overrides[get_args(ai.Reader)[1].dependency] = lambda: ctx
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="https://niroo.test"
            ) as api:
                answer = await api.post(
                    "/v1/ai/assist",
                    json={"surface": "home", "task": "explain", "context": {"active": 2}},
                )
                labels = await api.post(
                    "/v1/ai/classify",
                    headers={"Accept-Language": "fa"},
                    json={
                        "surface": "home",
                        "labels": [{"value": "a"}, {"value": "b"}],
                        "items": [{"id": "item", "text": "synthetic"}],
                    },
                )
                for response in (answer, labels):
                    assert response.status_code == 503, response.text
                    assert response.json()["code"] == "NIROO_AI_UNAVAILABLE"
                    assert "synthetic" not in response.text
                assert "unavailable" in answer.json()["title"]
                assert "در دسترس نیست" in labels.json()["title"]
        await runtime.sessionmaker.kw["bind"].dispose()
