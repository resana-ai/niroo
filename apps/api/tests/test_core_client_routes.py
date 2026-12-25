"""Public Core client methods validate dynamic route identifiers before issuing credentials."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
import pytest

from niroo_common.platform import PlatformClient, PlatformError, TokenProvider

pytestmark = pytest.mark.anyio
ORG = "org_demo"
BASE = "https://core.invalid/platform/v1"


@asynccontextmanager
async def capture() -> AsyncIterator[tuple[PlatformClient, list[bytes]]]:
    paths: list[bytes] = []

    def respond(request: httpx.Request) -> httpx.Response:
        paths.append(request.url.raw_path.split(b"?")[0])
        if request.url.path == "/token":
            return httpx.Response(200, json={"access_token": "test", "expires_in": 300})
        if request.url.raw_path.endswith(b"/gone"):
            return httpx.Response(404, json={"code": "not_found"})
        return httpx.Response(200, json={"url": "https://files.invalid/a", "version": 1})

    async with httpx.AsyncClient(
        base_url=BASE, transport=httpx.MockTransport(respond)
    ) as transport:
        tokens = TokenProvider(
            token_url="https://core.invalid/token",
            client_id="test",
            client_secret="test",
            http=transport,
        )
        client = PlatformClient(base_url=BASE, tokens=tokens, audience="client", http=transport)
        yield client, paths


@pytest.mark.parametrize(
    "bad",
    [
        "",
        ".",
        "..",
        "item/other",
        "item?next",
        "a@b",
        "item#fragment",
        "item\\file",
        "%2F",
        "x y",
        "abc\n",
        "a\0b",
        "a" * 256,
    ],
)
async def test_client_refuses_invalid_route_fields_before_any_request(bad: str) -> None:
    async with capture() as (client, paths):
        v = bad
        for invoke in (
            lambda: client.decide_approval(
                v, decision="reject", decided_by="usr", payload=None, user_token=None
            ),
            lambda: client.delete_memory(v),
            lambda: client.file_url(v),
            lambda: client.file_content(v),
            lambda: client.file_bytes(v),
            lambda: client.delete_file(v),
            lambda: client.verify_otp(v, "000000"),
            lambda: client.put_hire(v, {}, org=ORG),
            lambda: client.dsr_result(v, result={}),
            lambda: client.connector(v, "status", {}, org=ORG),
            lambda: client.connector("bale", v, {}, org=ORG),
            lambda: client.integration_call(org=ORG, provider=v, action="status", arguments={}),
            lambda: client.integration_call(org=ORG, provider="bale", action=v, arguments={}),
            lambda: client.companion_get(ORG, v),
            lambda: client.companion_cancel(ORG, v),
        ):
            with pytest.raises(PlatformError) as rejected:
                await invoke()
            assert rejected.value.status == 404
            assert not paths


async def test_valid_id_keeps_one_encoded_segment() -> None:
    async with capture() as (client, paths):
        assert await client.file_url("file:rec.1") == "https://files.invalid/a"
        assert paths == [b"/token", b"/platform/v1/files/file%3Arec.1/url"]
