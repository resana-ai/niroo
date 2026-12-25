import json
import threading
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest
from sqlalchemy import select

from niroo_api.db import SYSTEM_TENANT, tenant_session
from niroo_api.models import OutboundMessage
from niroo_api.services import sweeps
from niroo_api.services.context import Actor, Ctx
from niroo_common import signing

from ..conftest import Flow

pytestmark = pytest.mark.integration


class Receiver:
    def __init__(self) -> None:
        self.received: list[tuple[dict[str, str], bytes]] = []
        self.status = 200
        receiver = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                body = self.rfile.read(int(self.headers["Content-Length"]))
                receiver.received.append(({k.lower(): v for k, v in self.headers.items()}, body))
                self.send_response(receiver.status)
                self.end_headers()

            def log_message(self, *_: Any) -> None:
                return

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}/hooks/niroo"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def events(self) -> list[dict[str, Any]]:
        return [json.loads(body) for _, body in self.received]


@pytest.fixture
def receiver(flow: Flow) -> Iterator[Receiver]:
    assert flow.siblings.router is not None
    flow.siblings.router.route(host="127.0.0.1").pass_through()
    target = Receiver()
    yield target
    target.server.shutdown()


async def sweep(flow: Flow, after: timedelta = timedelta(0)) -> dict[str, int]:
    async with tenant_session(flow.runtime.sessionmaker, SYSTEM_TENANT) as session:
        ctx = Ctx(
            session=session,
            rt=flow.runtime,
            actor=Actor("system", "sweeps", "Niroo"),
            now=datetime.now(UTC) + after,
        )
        return await sweeps.run_all(ctx)


async def plus_owner(flow: Flow) -> tuple[str, dict[str, str]]:
    biz, headers = await flow.business()
    await flow.pay(headers, "plus")
    return biz, headers


async def test_plus_owners_receive_signed_events_with_ids_only(
    flow: Flow, receiver: Receiver
) -> None:
    _, free = await flow.business("usr_free_owner")
    refused = await flow.http.post("/v1/webhooks", json={"url": receiver.url}, headers=free)
    assert refused.status_code == 402
    assert refused.json()["product"] == "plus"

    _, headers = await plus_owner(flow)
    created = await flow.http.post(
        "/v1/webhooks",
        json={"url": receiver.url, "description": "Payroll system"},
        headers=headers,
    )
    assert created.status_code == 201, created.text
    secret = created.json()["secret"]
    webhook = created.json()["webhook"]
    assert secret.startswith("whsec_")
    assert len(webhook["events"]) == 5

    hire_id, code = await flow.published(headers)
    await flow.screen(code, "Sara Karimi")
    result = await sweep(flow)
    assert result["webhooks"] >= 3
    events = receiver.events()
    types = [e["type"] for e in events]
    assert {"niroo.hire.started", "niroo.job.published", "niroo.candidate.status_changed"} <= set(
        types
    )
    for headers_seen, body in receiver.received:
        assert signing.verify(body, headers_seen["resana-signature"], secret)
        assert headers_seen["resana-event-id"] == json.loads(body)["id"]
    published = next(e for e in events if e["type"] == "niroo.job.published")
    assert published["data"]["hire_id"] == hire_id
    assert published["data"]["channels"]
    flat = json.dumps(events, ensure_ascii=False)
    assert "Barista" not in flat
    assert "Sara" not in flat
    assert "+98" not in flat
    assert "apply_link" not in flat
    moved = next(e for e in events if e["type"] == "niroo.candidate.status_changed")
    assert {"from", "to", "candidate_id"} <= set(moved["data"])

    before = len(receiver.received)
    await sweep(flow)
    assert len(receiver.received) == before
    deliveries = (
        await flow.http.get(f"/v1/webhooks/{webhook['id']}/deliveries", headers=headers)
    ).json()
    assert deliveries
    assert {d["status"] for d in deliveries} == {"delivered"}

    tested = await flow.http.post(f"/v1/webhooks/{webhook['id']}/test", headers=headers)
    assert tested.json()["delivered"] is True
    assert receiver.events()[-1]["type"] == "niroo.webhook.test"
    listed = (await flow.http.get("/v1/webhooks", headers=headers)).json()
    assert listed[0]["last_delivery_at"] is not None
    assert listed[0]["failures"] == 0


async def test_failing_endpoints_are_retried_then_the_owner_is_told(
    flow: Flow, receiver: Receiver
) -> None:
    receiver.status = 500
    biz, headers = await plus_owner(flow)
    created = await flow.http.post(
        "/v1/webhooks",
        json={"url": receiver.url, "events": ["niroo.hire.started"]},
        headers=headers,
    )
    webhook_id = created.json()["webhook"]["id"]
    await flow.published(headers)
    await sweep(flow)
    assert len(receiver.received) == 1
    await sweep(flow, timedelta(seconds=10))
    assert len(receiver.received) == 1
    await sweep(flow, timedelta(seconds=31))
    assert len(receiver.received) == 2
    assert {e["type"] for e in receiver.events()} == {"niroo.hire.started"}
    pending = (await flow.http.get(f"/v1/webhooks/{webhook_id}/deliveries", headers=headers)).json()
    assert pending[0]["status"] == "pending"
    assert pending[0]["attempts"] == 2
    assert pending[0]["last_status"] == 500
    await sweep(flow, timedelta(hours=25))
    final = (await flow.http.get(f"/v1/webhooks/{webhook_id}/deliveries", headers=headers)).json()
    assert final[0]["status"] == "failed"
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        told = await session.scalar(
            select(OutboundMessage.text).where(OutboundMessage.kind == "webhook_failed")
        )
    assert told is not None
    assert "127.0.0.1" in told
    listed = (await flow.http.get("/v1/webhooks", headers=headers)).json()
    assert listed[0]["failures"] == 3


async def test_targets_are_checked_and_owners_manage_them(flow: Flow, receiver: Receiver) -> None:
    _, headers = await plus_owner(flow)
    settings = flow.runtime.settings
    settings.webhooks_allow_private = False
    try:
        for url, detail in (
            (receiver.url, "must use https"),
            ("https://127.0.0.1/hooks", "public internet"),
            ("https://10.1.2.3/hooks", "public internet"),
            ("https://user:pass@example.org/hooks", "isn't valid"),
            ("https://no-such-host.invalid/hooks", "couldn't find"),
        ):
            refused = await flow.http.post("/v1/webhooks", json={"url": url}, headers=headers)
            assert refused.status_code == 422, url
            assert detail in refused.json()["detail"], url
    finally:
        settings.webhooks_allow_private = True
    ids = []
    for n in range(5):
        made = await flow.http.post(
            "/v1/webhooks", json={"url": f"{receiver.url}/{n}"}, headers=headers
        )
        assert made.status_code == 201, made.text
        ids.append(made.json()["webhook"]["id"])
    sixth = await flow.http.post("/v1/webhooks", json={"url": receiver.url}, headers=headers)
    assert sixth.status_code == 409
    removed = await flow.http.delete(f"/v1/webhooks/{ids[0]}", headers=headers)
    assert removed.status_code == 204
    gone = await flow.http.post(f"/v1/webhooks/{ids[0]}/test", headers=headers)
    assert gone.status_code == 404
    assert len((await flow.http.get("/v1/webhooks", headers=headers)).json()) == 4
