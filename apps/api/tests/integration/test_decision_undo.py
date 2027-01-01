import asyncio
from datetime import timedelta

import pytest

from niroo_api.db import tenant_session
from niroo_api.models import Candidate, Decision

from ..conftest import Flow

pytestmark = [pytest.mark.anyio, pytest.mark.integration]


async def advanced(flow: Flow) -> tuple[str, dict[str, str], str, str, str]:
    tenant, headers = await flow.business()
    _, code = await flow.published(headers)
    candidate, _, _ = await flow.screen(code, "Roya Daryan")
    result = await flow.http.post(
        f"/v1/candidates/{candidate}/decisions", json={"type": "advance"}, headers=headers
    )
    assert result.status_code == 201, result.text
    activity = await flow.http.get("/v1/activity", headers=headers)
    entry = next(i for i in activity.json()["items"] if i["kind"] == "decision_advance")
    assert entry["undoable"] is True
    return tenant, headers, candidate, result.json()["decision_id"], entry["id"]


@pytest.mark.parametrize("entry_point", ["activity", "decision"])
async def test_undo_is_applied_once_across_both_views(flow: Flow, entry_point: str) -> None:
    tenant, headers, candidate, decision, entry = await advanced(flow)
    path = f"/v1/candidates/{candidate}"
    details = (await flow.http.get(path, headers=headers)).json()
    assert details["decision"]["undoable_until"] > details["decision"]["decided_at"]
    async with tenant_session(flow.runtime.sessionmaker, tenant) as db:
        before = await db.get(Candidate, candidate)
        assert before is not None
        version = before.version
    routes = {
        "activity": f"/v1/activity/{entry}/undo",
        "decision": f"/v1/decisions/{decision}/undo",
    }
    assert (await flow.http.post(routes[entry_point], headers=headers)).status_code == 200
    updated = (await flow.http.get(path, headers=headers)).json()
    assert updated["status"] == "screened"
    assert updated["decision"] is None
    async with tenant_session(flow.runtime.sessionmaker, tenant) as db:
        after = await db.get(Candidate, candidate)
        assert after is not None
        assert after.version == version + 1
    response = await flow.http.get("/v1/activity", headers=headers)
    assert not next(i for i in response.json()["items"] if i["id"] == entry)["undoable"]
    again = await flow.http.post(f"{path}/decisions", json={"type": "advance"}, headers=headers)
    assert again.status_code == 201
    for route in routes.values():
        assert (await flow.http.post(route, headers=headers)).status_code == 409
    latest = (await flow.http.get(path, headers=headers)).json()
    assert latest["status"] == "shortlisted"
    assert latest["decision"]["id"] == again.json()["decision_id"]


@pytest.mark.parametrize("reason", ["rejected", "expired"])
async def test_outdated_advance_cannot_claim_a_successful_undo(flow: Flow, reason: str) -> None:
    tenant, headers, candidate, decision, entry = await advanced(flow)
    path = f"/v1/candidates/{candidate}"
    if reason == "rejected":
        final = await flow.http.post(f"{path}/decisions", json={"type": "reject"}, headers=headers)
        assert final.status_code == 201
        final_id = final.json()["decision_id"]
        refused = await flow.http.post(f"/v1/decisions/{final_id}/undo", headers=headers)
        assert refused.status_code == 409
    else:
        async with tenant_session(flow.runtime.sessionmaker, tenant) as db:
            stale = await db.get(Decision, decision)
            assert stale is not None
            stale.decided_at -= timedelta(minutes=11)
    details = (await flow.http.get(path, headers=headers)).json()
    assert not details["decision"].get("undoable_until")
    response = await flow.http.get("/v1/activity", headers=headers)
    assert not next(i for i in response.json()["items"] if i["id"] == entry)["undoable"]
    for route in (f"/v1/activity/{entry}/undo", f"/v1/decisions/{decision}/undo"):
        assert (await flow.http.post(route, headers=headers)).status_code == 409
    async with tenant_session(flow.runtime.sessionmaker, tenant) as db:
        unchanged = await db.get(Decision, decision)
        assert unchanged is not None
        assert unchanged.undone_at is None


async def test_simultaneous_undo_has_one_winner(flow: Flow) -> None:
    _, headers, candidate, decision, entry = await advanced(flow)
    results = await asyncio.gather(
        flow.http.post(f"/v1/decisions/{decision}/undo", headers=headers),
        flow.http.post(f"/v1/activity/{entry}/undo", headers=headers),
    )
    assert sorted(r.status_code for r in results) == [200, 409]
    details = (await flow.http.get(f"/v1/candidates/{candidate}", headers=headers)).json()
    assert details["status"] == "screened"


async def test_two_tabs_cannot_create_two_live_advances(flow: Flow) -> None:
    _, headers = await flow.business()
    _, code = await flow.published(headers)
    candidate, _, _ = await flow.screen(code, "Roya Daryan")
    path = f"/v1/candidates/{candidate}/decisions"
    results = await asyncio.gather(
        flow.http.post(path, headers=headers, json={"type": "advance"}),
        flow.http.post(path, headers=headers, json={"type": "advance"}),
    )
    assert sorted(r.status_code for r in results) == [201, 409]
    response = await flow.http.get("/v1/activity", headers=headers)
    assert sum(i["kind"] == "decision_advance" for i in response.json()["items"]) == 1
