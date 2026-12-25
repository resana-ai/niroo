"""Channel labels and handles must fit the provider and database contract."""

import pytest

from ..conftest import Flow

pytestmark = pytest.mark.integration


async def test_handle_at_limit_cannot_overflow_provider_title(flow: Flow) -> None:
    _, headers = await flow.business("usr_wide_channel")
    handle = "n" * 120
    result = await flow.http.post(
        "/v1/channels", headers=headers, json={"platform": "telegram", "handle": handle}
    )
    assert result.status_code == 201, result.text
    channel = result.json()
    assert channel["handle"] == handle
    assert len(channel["title"]) <= 120


async def test_empty_handle_does_not_reach_channel_provider(flow: Flow) -> None:
    _, headers = await flow.business("usr_empty_channel")
    for handle in ["@@", "   ", "  @  "]:
        result = await flow.http.post(
            "/v1/channels", headers=headers, json={"platform": "bale", "handle": handle}
        )
        assert result.status_code == 422
    assert (await flow.http.get("/v1/channels", headers=headers)).json() == []
