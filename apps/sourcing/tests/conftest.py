import json
from collections.abc import AsyncIterator, Iterator
from dataclasses import dataclass, field
from typing import Any

import httpx
import pytest
import respx
from asgi_lifespan import LifespanManager
from testcontainers.core.container import DockerContainer
from testcontainers.core.wait_strategies import HttpWaitStrategy

from niroo_sourcing.main import build_runtime, create_app
from niroo_sourcing.runtime import Runtime
from niroo_sourcing.settings import Settings
from niroo_sourcing.storage import MemoryStorage, Storage
from niroo_testkit import IDENTITY, KEYS, Outside

API = "http://api.test/internal/v1"
CHAT = "http://chat.test/internal/v1"
S3_IMAGE = "chrislusf/seaweedfs:4.48"


def settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "oauth_endpoint": f"{IDENTITY}/oauth/token",
        "oidc_issuer": IDENTITY,
        "api_internal_url": "http://api.test",
        "chat_internal_url": "http://chat.test",
        "web_url": "http://niroo.test",
        "storage": "memory",
        "run_consumers": False,
        **overrides,
    }
    return Settings.model_validate(values)


@pytest.fixture(scope="session")
def s3_endpoint() -> Iterator[str]:
    container = (
        DockerContainer(S3_IMAGE)
        .with_command("server -s3 -dir=/data")
        .with_exposed_ports(8333)
        .waiting_for(HttpWaitStrategy(8333, "/").for_status_code(200).with_startup_timeout(60))
    )
    with container:
        yield f"http://{container.get_container_host_ip()}:{container.get_exposed_port(8333)}"


@dataclass
class Channels:
    router: respx.MockRouter
    posts: list[dict[str, Any]] = field(default_factory=list)
    deletes: list[dict[str, Any]] = field(default_factory=list)

    def _post(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        self.posts.append({**body, "business": request.headers.get("X-Niroo-Business")})
        return httpx.Response(
            200, json={"url": f"https://ble.ir/cafe/{len(self.posts)}", "external_id": "x"}
        )

    def _delete(self, request: httpx.Request) -> httpx.Response:
        self.deletes.append(json.loads(request.content))
        return httpx.Response(200, json={"deleted": True})


@pytest.fixture
def world() -> Iterator[Channels]:
    with respx.mock(assert_all_called=False, using="httpx") as router:
        Outside().install(router)
        state = Channels(router)
        router.post(f"{CHAT}/channels/post").mock(side_effect=state._post)
        router.post(f"{CHAT}/channels/delete").mock(side_effect=state._delete)
        router.route(host="sourcing.test").pass_through()
        router.route(host="openrouter.ai").pass_through()
        router.route(host__regex=r"^(localhost|127\.0\.0\.1|172\..*|.*docker.*)$").pass_through()
        yield state


async def make_client(
    settings: Settings, storage: Storage | None
) -> AsyncIterator[tuple[httpx.AsyncClient, Runtime]]:
    async with httpx.AsyncClient() as http:
        rt = build_runtime(settings, http=http, storage=storage, verifier=KEYS.verifier())
        app = create_app(settings, runtime=rt)
        async with (
            LifespanManager(app),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://sourcing.test"
            ) as client,
        ):
            yield client, rt


@pytest.fixture
async def memory(world: Channels) -> AsyncIterator[tuple[httpx.AsyncClient, Runtime]]:
    del world
    async for pair in make_client(settings(), MemoryStorage()):
        yield pair


@pytest.fixture
async def s3(world: Channels, s3_endpoint: str) -> AsyncIterator[tuple[httpx.AsyncClient, Runtime]]:
    del world
    async for pair in make_client(settings(storage="s3", s3_endpoint=s3_endpoint), None):
        yield pair
