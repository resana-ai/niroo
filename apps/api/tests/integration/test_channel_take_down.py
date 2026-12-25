"""Taking one own Bale or Telegram channel off a running hire: the publication waits as
"removing" until the sourcing worker has the post down, shows the channel's refusal so the
owner can try again, and is removed at once when there is nothing to take down."""

import json
from typing import Any

import pytest
from sqlalchemy import select

from niroo_api.db import SYSTEM_TENANT, tenant_session
from niroo_api.models import OutboxEvent

from ..conftest import Flow, service_headers

pytestmark = pytest.mark.integration


async def removals(flow: Flow) -> list[str]:
    async with tenant_session(flow.runtime.sessionmaker, SYSTEM_TENANT) as session:
        rows = (await session.scalars(select(OutboxEvent).order_by(OutboxEvent.created_at))).all()
    return [
        event["data"]["publication_id"]
        for event in (json.loads(row.payload) for row in rows)
        if event["type"] == "niroo.int.publication.removed"
    ]


async def channels(flow: Flow, hire_id: str, headers: dict[str, str]) -> dict[str, Any]:
    listed = await flow.http.get(f"/v1/hires/{hire_id}/publications", headers=headers)
    assert listed.status_code == 200, listed.text
    return {p["channel"]: p for p in listed.json()}


async def test_an_own_channel_post_is_removed_only_once_it_is_down(flow: Flow) -> None:
    biz, headers = await flow.business("usr_take_down")
    for platform, handle in (("telegram", "@naranj_jobs"), ("bale", "naranj_bale")):
        connected = await flow.http.post(
            "/v1/channels", json={"platform": platform, "handle": handle}, headers=headers
        )
        assert connected.status_code == 201, connected.text
    hire_id, _ = await flow.published(headers)
    pubs = await channels(flow, hire_id, headers)
    telegram, bale, resana = pubs["own_telegram"], pubs["own_bale"], pubs["resana"]
    worker = service_headers("niroo-sourcing", biz)
    for pub, url in ((telegram, "https://t.me/naranj_jobs/71"), (bale, None)):
        posted = await flow.http.patch(
            f"/internal/v1/publications/{pub['id']}",
            json={"status": "published", "url": url},
            headers=worker,
        )
        assert posted.status_code == 200, posted.text

    gone = await flow.http.delete(f"/v1/publications/{telegram['id']}", headers=headers)
    assert gone.status_code == 204, gone.text
    pending = (await channels(flow, hire_id, headers))["own_telegram"]
    assert (pending["status"], pending["error"]) == ("removing", None)
    assert await removals(flow) == [telegram["id"]]

    refused = await flow.http.patch(
        f"/internal/v1/publications/{telegram['id']}",
        json={"status": "removing", "error": "The channel didn't take the post down (422)."},
        headers=worker,
    )
    assert refused.status_code == 200, refused.text
    shown = (await channels(flow, hire_id, headers))["own_telegram"]
    assert (shown["status"], shown["error"]) == (
        "removing",
        "The channel didn't take the post down (422).",
    )
    again = await flow.http.delete(f"/v1/publications/{telegram['id']}", headers=headers)
    assert again.status_code == 204, again.text
    retried = (await channels(flow, hire_id, headers))["own_telegram"]
    assert (retried["status"], retried["error"]) == ("removing", None)
    assert await removals(flow) == [telegram["id"], telegram["id"]]

    down = await flow.http.patch(
        f"/internal/v1/publications/{telegram['id']}", json={"status": "removed"}, headers=worker
    )
    assert down.status_code == 200, down.text
    assert (await channels(flow, hire_id, headers))["own_telegram"]["status"] == "removed"

    nothing = await flow.http.delete(f"/v1/publications/{bale['id']}", headers=headers)
    assert nothing.status_code == 204, nothing.text
    assert (await channels(flow, hire_id, headers))["own_bale"]["status"] == "removed"
    plain = await flow.http.delete(f"/v1/publications/{resana['id']}", headers=headers)
    assert plain.status_code == 204, plain.text
    assert (await channels(flow, hire_id, headers))["resana"]["status"] == "removed"
