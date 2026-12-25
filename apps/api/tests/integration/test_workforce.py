"""Budget decisions, tenant isolation, effective dates and the live candidate roster."""

import asyncio
from datetime import UTC, date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest

from niroo_api.db import tenant_session
from niroo_api.models import BusinessMember, Candidate, Decision, HireProject
from niroo_api.runtime import Runtime
from niroo_common.ids import new_id

from ..conftest import Flow, agent_headers, owner_headers
from .test_mcp import call
from .test_search import stock

pytestmark = pytest.mark.integration


def proposal(day: date, branch: str = "Valiasr", shift: str = "morning") -> dict[str, Any]:
    return {
        "effective_from": day.isoformat(),
        "branch": branch,
        "shift": shift,
        "salary_rial": 173_000_001,
        "benefits_rial": 7_921_062,
        "assumptions": "Includes meal allowance, excludes overtime.",
    }


async def staffed(runtime: Runtime, biz: str, hire: str, today: date) -> list[str]:
    ids = [new_id("cand") for _ in range(5)]
    async with tenant_session(runtime.sessionmaker, biz) as session:
        for i, cid in enumerate(ids):
            session.add(
                Candidate(
                    id=cid,
                    tenant_id=biz,
                    hire_id=hire,
                    ordinal=i + 1,
                    display_name=f"Test {i}",
                    status="hired" if i != 4 else "withdrawn",
                    source="ad",
                )
            )
        await session.flush()
        for i, cid in enumerate(ids):
            session.add(
                Decision(
                    id=new_id("dec"),
                    candidate_id=cid,
                    tenant_id=biz,
                    hire_id=hire,
                    type="hire",
                    decided_by="owner",
                    from_status="interviewed",
                    start_date=None if i == 0 else today + timedelta(days=1 if i == 2 else 0),
                    undone_at=datetime.now(UTC) if i == 3 else None,
                )
            )
    return ids


async def test_approvals_and_coverage(flow: Flow, runtime: Runtime) -> None:
    biz, owner = await flow.business("usr_budget_owner")
    _, other = await flow.business("usr_other_owner")
    today = datetime.now(ZoneInfo("Asia/Tehran")).date()
    tomorrow = today + timedelta(days=1)
    rows = await stock(
        runtime, biz, 0, barista={"role_title": "Barista", "headcount": 4, "hired_count": 4}
    )
    hire = rows["barista"]
    active = await staffed(runtime, biz, hire, today)
    expenses = proposal(today)
    path = f"/v1/hires/{hire}/budgets"
    delegate = owner_headers("usr_budget_delegate", biz)
    read_only = owner_headers("usr_budget_viewer", biz)
    agent = agent_headers("usr_budget_owner", biz)
    async with tenant_session(runtime.sessionmaker, biz) as session:
        for role in ["delegate", "viewer"]:
            session.add(
                BusinessMember(
                    id=new_id("mem"),
                    resana_user_id=f"usr_budget_{role}",
                    role=role,
                    display_name="Planner",
                    powers=["project"] if role == "delegate" else [],
                    tenant_id=biz,
                    business_id=biz,
                )
            )
    for who in [read_only, agent]:
        assert (await flow.http.get("/v1/workforce", headers=who)).status_code == 403
        assert (
            await flow.http.post(path, json=expenses, headers={**who, "If-Match": "1"})
        ).status_code == 403
    assert (
        await flow.http.post(path, json=expenses, headers={**other, "If-Match": "1"})
    ).status_code == 404
    assert (await flow.http.post(path, json=expenses, headers=owner)).status_code == 428
    assert (
        await flow.http.post(path, json=expenses, headers={**owner, "If-Match": "5"})
    ).status_code == 412
    edit = {**delegate, "If-Match": "1"}
    invalid_cases: list[dict[str, Any]] = [
        dict(branch="  "),
        dict(assumptions=""),
        dict(shift="invalid"),
        dict(salary_rial=0),
        dict(benefits_rial=1.5),
        dict(seats=1),
        dict(approver_name="Imposter"),
        proposal(today - timedelta(days=1)),
    ]
    for invalid in invalid_cases:
        assert (
            await flow.http.post(path, json=expenses | invalid, headers=edit)
        ).status_code == 422
    proposals = await asyncio.gather(
        *(flow.http.post(path, json=expenses, headers=edit) for _ in range(2))
    )
    assert sorted(resp.status_code for resp in proposals) == [201, 409], [
        resp.text for resp in proposals
    ]
    budget = next(r.json() for r in proposals if r.status_code == 201)
    assert budget["status"] == "pending"
    assert budget["requester_name"] == "Planner"
    assert budget["approver_name"]
    assert budget["currency"] == "IRR"
    assert budget["salary_rial"] == 173_000_001
    assert budget["seats"] == 4
    decision = f"/v1/workforce/{budget['id']}/decision"
    approve = {"decision": "approve", "note": "Approved for this location"}
    for who in [delegate, read_only, agent]:
        assert (await flow.http.post(decision, json=approve, headers=who)).status_code == 403
    assert (await flow.http.post(decision, json=approve, headers=other)).status_code == 404

    async def report(**params: str) -> dict[str, Any]:
        response = await flow.http.get("/v1/workforce", params=params, headers=owner)
        assert response.status_code == 200, response.text
        return dict(response.json())

    before = await report()
    assert before["approved_seats"] == 0
    assert before["pending_count"] == 1
    for who, expected in [(owner, 1), (delegate, 0), (read_only, 0)]:
        actor = (await flow.http.get("/v1/me", headers=who)).json()
        assert (
            next(row["pending_budgets"] for row in actor["businesses"] if row["business_id"] == biz)
            == expected
        )
    pending = await report(mode="pending")
    assert pending["items"][0]["can_approve"]
    assert pending["items"][0]["budget"] == budget
    decisions = await asyncio.gather(
        *(flow.http.post(decision, json=approve, headers=owner) for _ in range(2))
    )
    assert sorted(resp.status_code for resp in decisions) == [200, 409]
    now = await report(branch="Valiasr", shift="morning", as_of=today.isoformat())
    assert (now["approved_seats"], now["active_hires"], now["shortfall"]) == (4, 2, 2)
    assert {a["candidate_id"] for a in now["items"][0]["hires"]} == set(active[:2])
    assert (await report(as_of=tomorrow.isoformat()))["shortfall"] == 1
    assert (await report(shift="night"))["total"] == 0
    read = await call(
        flow,
        agent,
        "get_insights",
        staffing=True,
        branch="Valiasr",
        shift="morning",
        as_of=tomorrow.isoformat(),
    )
    assert read["staffing"] == {
        "as_of": tomorrow.isoformat(),
        "approved_seats": 4,
        "active_hires": 3,
        "shortfall": 1,
    }
    narrow = owner_headers("usr_budget_owner", biz, scope="niroo.hires:read")
    assert (await flow.http.get("/v1/workforce", headers=narrow)).status_code == 403
    assert (await call(flow, narrow, "get_insights", staffing=True))[
        "error"
    ] == "insufficient-scope"
    assert "staffing" not in await call(flow, narrow, "get_insights")
    approved_read = await call(flow, delegate, "get_insights", staffing=True)
    assert approved_read["staffing"]["shortfall"] == 2
    denied = await call(flow, read_only, "get_insights", staffing=True)
    assert denied["error"] == "forbidden"
    assert (await call(flow, other, "get_insights", staffing=True))["staffing"][
        "approved_seats"
    ] == 0
    assert (await flow.http.get("/v1/workforce", headers=other)).json()["branches"] == []
    # A transfer supersedes an assignment before branch filtering, not after.
    move = await flow.http.post(path, json=proposal(tomorrow, "Karaj", "night"), headers=edit)
    assert move.status_code == 201
    replace = await flow.http.post(
        f"/v1/workforce/{move.json()['id']}/decision", json=approve, headers=owner
    )
    assert replace.status_code == 200
    assert (await report(branch="Valiasr", as_of=tomorrow.isoformat()))["total"] == 0
    assert (await report(branch="Karaj", as_of=tomorrow.isoformat()))["active_hires"] == 3
    assert (await report(branch="Valiasr"))["total"] == 1
    assert (await report(mode="history"))["total"] == 2
    assert (await report(mode="pending"))["total"] == 0


async def test_changed_seats_require_rejection(flow: Flow, runtime: Runtime) -> None:
    biz, owner = await flow.business("usr_stale_plan")
    rows = await stock(runtime, biz, 0, target={"headcount": 5})
    hire = rows["target"]
    today = datetime.now(ZoneInfo("Asia/Tehran")).date()
    plan = await flow.http.post(
        f"/v1/hires/{hire}/budgets", json=proposal(today), headers={**owner, "If-Match": "1"}
    )
    assert plan.status_code == 201
    decide = f"/v1/workforce/{plan.json()['id']}/decision"
    async with tenant_session(runtime.sessionmaker, biz) as session:
        project = await session.get(HireProject, hire)
        assert project
        project.headcount = 11
        project.version += 1
    review = (await flow.http.get("/v1/workforce?mode=pending", headers=owner)).json()["items"][0]
    assert not review["can_approve"]
    assert review["budget"]["seats"] == 5
    assert (
        await flow.http.post(decide, json={"decision": "approve"}, headers=owner)
    ).status_code == 409
    rejection = await flow.http.post(
        decide, json={"decision": "reject", "note": "Confirm new target"}, headers=owner
    )
    assert rejection.status_code == 200
    assert rejection.json()["decision_note"] == "Confirm new target"
    assert (await flow.http.get("/v1/workforce", headers=owner)).json()["approved_seats"] == 0
    fresh = await flow.http.post(
        f"/v1/hires/{hire}/budgets", json=proposal(today), headers={**owner, "If-Match": "2"}
    )
    assert fresh.status_code == 201
    assert fresh.json()["seats"] == 11


async def test_all_pages_count_only_one_approved_plan_per_project(
    flow: Flow, runtime: Runtime
) -> None:
    biz, owner = await flow.business("usr_paged_staffing")
    many = await stock(runtime, biz, 0, **{f"plan{i}": {"headcount": 2} for i in range(21)})
    today = datetime.now(ZoneInfo("Asia/Tehran")).date()
    for hire in [*many.values(), many["plan0"]]:
        plan = await flow.http.post(
            f"/v1/hires/{hire}/budgets", json=proposal(today), headers={**owner, "If-Match": "1"}
        )
        assert plan.status_code == 201
        new = await flow.http.post(
            f"/v1/workforce/{plan.json()['id']}/decision",
            json={"decision": "approve"},
            headers=owner,
        )
        assert new.status_code == 200
    first = (await flow.http.get("/v1/workforce", headers=owner)).json()
    second = (await flow.http.get("/v1/workforce?page=2", headers=owner)).json()
    for result in (first, second):
        assert result["total"] == 21
        assert result["approved_seats"] == 42
        assert result["shortfall"] == 42
    assert len(first["items"]) == 20
    assert len(second["items"]) == 1
    assert {r["budget"]["hire_id"] for r in first["items"] + second["items"]} == set(many.values())
