import asyncio
import json
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import select

from niroo_api.db import SYSTEM_TENANT, tenant_session
from niroo_api.jobs.usage import usage
from niroo_api.models import Candidate, OutboundMessage, ProjectUsage
from niroo_api.services.context import SYSTEM, Ctx
from niroo_common.ids import new_id

from ..conftest import Flow, service_headers

pytestmark = pytest.mark.integration


async def _setup(flow: Flow) -> tuple[str, str, str]:
    biz, owner = await flow.business()
    hire, _ = await flow.published(owner)
    candidate = new_id("cand")
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        session.add(Candidate(id=candidate, hire_id=hire, tenant_id=biz, channel="sms"))
    return biz, hire, candidate


async def test_project_voice_uses_seconds_and_reports_only_new_minutes(
    flow: Flow, monkeypatch: pytest.MonkeyPatch
) -> None:
    biz, _, candidate = await _setup(flow)
    monkeypatch.setattr(flow.runtime.settings, "platform", "resana")
    assert flow.siblings.router is not None
    post = flow.siblings.router.post("http://localhost:8090/platform/v1/usage").mock(
        return_value=httpx.Response(202, json={"accepted": True})
    )
    h = service_headers("niroo-chat", biz)
    path = f"/internal/v1/candidates/{candidate}/usage"

    async def reserve(key: str, seconds: int) -> dict[str, str]:
        result = await flow.http.post(
            path, json={"meter": "asr_seconds", "reference": key, "quantity": seconds}, headers=h
        )
        assert result.status_code == 200
        return dict(result.json())

    async def confirm(receipt: str, *, used: bool) -> str:
        result = await flow.http.post(
            f"/internal/v1/usage/{receipt}/result", json={"used": used}, headers=h
        )
        assert result.status_code == 200
        return str(result.json()["status"])

    receipt = (await reserve("voice-a", 20))["id"]
    assert (await reserve("voice-a", 20))["status"] == "held"
    assert await confirm(receipt, used=True) == "used"
    assert await confirm(receipt, used=False) == "used"
    assert (await reserve("voice-a", 20))["status"] == "used"
    assert await confirm((await reserve("voice-b", 40))["id"], used=True) == "used"
    assert await confirm((await reserve("voice-c", 3))["id"], used=True) == "used"
    assert await confirm((await reserve("failed", 42))["id"], used=False) == "released"
    async with tenant_session(flow.runtime.sessionmaker, SYSTEM_TENANT) as session:
        ctx = Ctx(session=session, rt=flow.runtime, actor=SYSTEM)
        assert await usage(ctx) == {"reported": 2}
        assert await usage(ctx) == {"reported": 0}
    assert [json.loads(call.request.content)["quantity"] for call in post.calls] == [1, 1]
    assert len({call.request.headers["idempotency-key"] for call in post.calls}) == 2
    for i in range(9):
        await confirm((await reserve(f"voice-{i}", 180))["id"], used=True)
    answers = await asyncio.gather(reserve("last-a", 117), reserve("last-b", 117))
    assert sorted(r["status"] for r in answers) == ["exhausted", "reserved"]
    assert await reserve("too-many", 1) == {"status": "exhausted"}
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        row = await session.scalar(select(ProjectUsage).where(ProjectUsage.settled_at.is_(None)))
        assert row is not None
        row.held_until = datetime.now(UTC) - timedelta(seconds=1)
    assert (await reserve("released-time", 117))["status"] == "reserved"


async def test_project_sms_is_bound_to_one_message_and_reserves_before_dispatch(flow: Flow) -> None:
    biz, hire, candidate = await _setup(flow)
    other, _ = await flow.business("another_owner")
    h = service_headers("niroo-chat", biz)
    ids = [new_id("out") for _ in range(21)]
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        session.add_all(
            OutboundMessage(
                id=ref,
                tenant_id=biz,
                hire_id=hire,
                candidate_id=candidate,
                recipient="candidate",
                kind="sms_link",
                text="test",
            )
            for ref in ids
        )
    path = f"/internal/v1/candidates/{candidate}/usage"

    async def hold(i: int) -> dict[str, str]:
        response = await flow.http.post(
            path, json={"meter": "sms", "quantity": 1, "reference": ids[i]}, headers=h
        )
        assert response.status_code == 200
        return dict(response.json())

    responses = await asyncio.gather(*[hold(i) for i in range(21)])
    assert [r["status"] for r in responses].count("reserved") == 20
    assert [r["status"] for r in responses].count("exhausted") == 1
    held = next(item["id"] for item in responses if "id" in item)
    confirm = f"/internal/v1/usage/{held}/result"
    assert (
        await flow.http.post(
            confirm, json={"used": True}, headers=service_headers("niroo-chat", other)
        )
    ).status_code == 404
    assert (
        await flow.http.post(
            confirm, json={"used": True}, headers=service_headers("niroo-agent", biz)
        )
    ).status_code == 403
    assert (await flow.http.post(confirm, json={"used": False}, headers=h)).json() == {
        "status": "released"
    }
    index = next(i for i, item in enumerate(responses) if item["status"] == "exhausted")
    assert (await hold(index))["status"] == "reserved"
