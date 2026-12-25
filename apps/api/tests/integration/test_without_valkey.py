"""Valkey away: what people do on the pages goes on and is still done once; reads of an assistant
go on; its change, which only the shared memory keeps from happening twice, is refused."""

from typing import Any

import pytest

from niroo_api.main import build_runtime

pytestmark = pytest.mark.integration


async def test_the_page_goes_on_and_only_an_agents_change_is_refused(
    flow: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    away = flow.runtime.settings.model_copy(update={"redis_url": "redis://127.0.0.1:1/0"})
    monkeypatch.setattr(flow.runtime, "kv", build_runtime(away, http=flow.http).kv)
    _, owner = await flow.business("usr_without_valkey")

    async def tool(name: str, **arguments: Any) -> dict[str, Any]:
        answer = await flow.http.post(
            "/mcp/",
            headers={
                **owner,
                "Accept": "application/json, text/event-stream",
                "MCP-Protocol-Version": "2025-11-25",
                "Idempotency-Key": "k1",
            },
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": name, "arguments": arguments},
            },
        )
        assert answer.status_code == 200, answer.text
        return dict(answer.json()["result"])

    async def hires() -> list[Any]:
        listed = await flow.http.get("/v1/hires", headers=owner)
        assert listed.status_code == 200, listed.text
        found = listed.json()
        return list(found if isinstance(found, list) else found["items"])

    keyed = {**owner, "Idempotency-Key": "page-1"}
    sent = {"text": "I need a barista for the evening shift"}
    first = await flow.http.post("/v1/hires", json=sent, headers=keyed)
    assert first.status_code == 201, first.text
    again = await flow.http.post("/v1/hires", json=sent, headers=keyed)
    assert again.json() == first.json()
    before = await hires()
    assert len(before) == 1

    assert not (await tool("list_hires")).get("isError")
    said = await tool("pause_hire", hire_id=first.json()["hire_id"])
    assert "nothing was done" in said["content"][0]["text"]
    assert await hires() == before
