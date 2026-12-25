from collections.abc import AsyncIterator

import httpx
import pytest
from asgi_lifespan import LifespanManager

from niroo_api.main import build_runtime, create_app
from niroo_api.runtime import Runtime
from niroo_common.bus import MemoryBus
from niroo_common.kv import MemoryKV
from niroo_testkit import KEYS

from ..conftest import Flow, Siblings, settings_for

pytestmark = pytest.mark.integration

CORE = "http://core.test/platform/v1"


@pytest.fixture
async def stack(database_url: str, siblings: Siblings) -> AsyncIterator[Flow]:
    on_stack = settings_for(database_url).model_copy(
        update={
            "platform": "resana",
            "platform_api_url": CORE,
            "client_id": "niroo-api",
            "core_register": False,
        }
    )
    async with httpx.AsyncClient() as http:
        rt: Runtime = build_runtime(
            on_stack, http=http, kv=MemoryKV(), publisher=MemoryBus(), verifier=KEYS.verifier()
        )
        app = create_app(on_stack, runtime=rt)
        async with (
            LifespanManager(app),
            httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c,
        ):
            yield Flow(c, rt, siblings)


async def test_on_the_stack_a_channel_rides_on_the_bot_connected_in_the_hub(stack: Flow) -> None:
    router = stack.siblings.router
    assert router is not None
    listed = router.get(f"{CORE}/integrations/connections").mock(
        return_value=httpx.Response(
            200,
            json={
                "items": [
                    {"provider": "telegram", "status": "active", "legacy": False},
                    {"provider": "bale", "status": "error", "legacy": False},
                ]
            },
        )
    )
    biz, headers = await stack.business("usr_hub_channel")
    made = await stack.http.post(
        "/v1/channels",
        json={"platform": "telegram", "handle": "@naranj_jobs"},
        headers=headers,
    )
    assert made.status_code == 201, made.text
    channel = made.json()
    assert channel["platform"] == "telegram"
    assert channel["handle"] == "naranj_jobs"
    assert channel["bot_is_admin"] is True
    assert channel["status"] == "active"
    assert listed.calls[-1].request.headers["x-resana-org"] == biz
    from niroo_api.db import tenant_session
    from niroo_api.models import OwnChannel

    async with tenant_session(stack.runtime.sessionmaker, biz) as session:
        row = await session.get(OwnChannel, channel["id"])
        assert row is not None
        assert row.connection_id == "hub:telegram"

    refused = await stack.http.post(
        "/v1/channels", json={"platform": "bale", "handle": "naranj"}, headers=headers
    )
    assert refused.status_code == 422, refused.text
    assert refused.json()["code"] == "NIROO_CHANNEL_BOT_NOT_CONNECTED"
    listed.mock(side_effect=httpx.ConnectError("core is down"))
    down = await stack.http.post(
        "/v1/channels", json={"platform": "telegram", "handle": "other"}, headers=headers
    )
    assert down.status_code == 503, down.text
    channels = await stack.http.get("/v1/channels", headers=headers)
    assert [c["handle"] for c in channels.json()] == ["naranj_jobs"]
