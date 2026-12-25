import asyncio
from collections.abc import Iterator
from contextlib import AsyncExitStack
from dataclasses import dataclass

import httpx
import pytest
import respx
import schemathesis
from asgi_lifespan import LifespanManager
from hypothesis import HealthCheck, settings
from schemathesis.checks import not_a_server_error
from schemathesis.specs.openapi.checks import (
    content_type_conformance,
    response_headers_conformance,
    response_schema_conformance,
    status_code_conformance,
)
from testcontainers.community.postgres import PostgresContainer

from niroo_api.main import build_runtime, create_app
from niroo_api.settings import Settings
from niroo_common.bus import MemoryBus
from niroo_common.kv import MemoryKV

from ..conftest import KEYS, Siblings, owner_headers, provision, settings_for

pytestmark = pytest.mark.contract

SCHEMA = schemathesis.openapi.from_dict(create_app(Settings()).openapi())
CHECKS = [
    not_a_server_error,
    status_code_conformance,
    content_type_conformance,
    response_schema_conformance,
    response_headers_conformance,
]


@dataclass
class Live:
    runner: asyncio.Runner
    client: httpx.AsyncClient
    headers: dict[str, str]


@pytest.fixture(scope="module")
def live(postgres: PostgresContainer) -> Iterator[Live]:
    url = provision(postgres, "niroo_contract")
    runner = asyncio.Runner()
    router = respx.mock(assert_all_called=False)
    Siblings().install(router)
    router.route(host="test").pass_through()
    router.start()
    stack = AsyncExitStack()

    async def start() -> tuple[httpx.AsyncClient, dict[str, str]]:
        http = await stack.enter_async_context(httpx.AsyncClient())
        rt = build_runtime(
            settings_for(url),
            http=http,
            kv=MemoryKV(),
            publisher=MemoryBus(),
            verifier=KEYS.verifier(),
        )
        stack.push_async_callback(rt.sessionmaker.kw["bind"].dispose)
        app = create_app(rt.settings, runtime=rt)
        await stack.enter_async_context(LifespanManager(app))
        client = await stack.enter_async_context(
            httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")
        )
        created = await client.post(
            "/v1/business",
            json={"name": "Contract Café", "city": "Shiraz", "industry": "cafe_restaurant"},
            headers=owner_headers("usr_contract"),
        )
        biz = created.json()["id"]
        headers = owner_headers("usr_contract", biz)
        await client.post("/v1/hires", json={"text": "I need a barista"}, headers=headers)
        return client, headers

    client, headers = runner.run(start())
    try:
        yield Live(runner, client, headers)
    finally:
        runner.run(stack.aclose())
        runner.close()
        router.stop()


def as_file(value: object) -> object:
    if isinstance(value, tuple):
        filename, content, *rest = value
        return (filename, content if isinstance(content, (bytes, str)) else str(content), *rest)
    return value if isinstance(value, (bytes, str)) else str(value)


@SCHEMA.exclude(path_regex=r"^/v1/ops/").parametrize()
@settings(
    max_examples=6,
    deadline=None,
    database=None,
    suppress_health_check=list(HealthCheck),
)
def test_api_honours_its_openapi_contract(case: schemathesis.Case, live: Live) -> None:
    kwargs = case.as_transport_kwargs(base_url="http://test", headers=live.headers)
    kwargs.pop("cookies", None)
    if isinstance(kwargs.get("data"), (bytes, str)):
        kwargs["content"] = kwargs.pop("data")
    if kwargs.get("files"):
        kwargs["files"] = [(name, as_file(value)) for name, value in kwargs["files"]]
    response = live.runner.run(live.client.request(**kwargs))
    response.request.read()
    case.validate_response(response, checks=CHECKS)
