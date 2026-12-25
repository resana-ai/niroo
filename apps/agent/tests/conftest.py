from collections.abc import AsyncIterator, Iterator

import httpx
import pytest
import respx
from asgi_lifespan import LifespanManager

from niroo_agent.main import build_runtime, create_app
from niroo_agent.runtime import Runtime
from niroo_agent.settings import Settings
from niroo_common.kv import MemoryKV
from niroo_testkit import IDENTITY, KEYS, Outside

API = "http://api.test/internal/v1"


def settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "oauth_endpoint": f"{IDENTITY}/oauth/token",
        "oidc_issuer": IDENTITY,
        "redis_url": "memory://",
        "api_internal_url": "http://api.test",
        "chat_internal_url": "http://chat.test",
        "web_url": "http://niroo.test",
        "run_scheduler": False,
        "run_consumers": False,
        **overrides,
    }
    return Settings.model_validate(values)


@pytest.fixture
def router() -> Iterator[respx.MockRouter]:
    with respx.mock(assert_all_called=False, using="httpx") as mock:
        Outside().install(mock)
        mock.route(host="agent.test").pass_through()
        yield mock


@pytest.fixture
async def runtime(router: respx.MockRouter) -> AsyncIterator[Runtime]:
    del router
    async with httpx.AsyncClient() as http:
        yield build_runtime(settings(), http=http, kv=MemoryKV(), verifier=KEYS.verifier())


@pytest.fixture
async def client(runtime: Runtime) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(runtime.settings, runtime=runtime)
    async with (
        LifespanManager(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://agent.test"
        ) as http,
    ):
        yield http
