from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import select

from niroo_api.db import SYSTEM_TENANT, tenant_session
from niroo_api.jobs.deadline import deadline
from niroo_api.jobs.retention import retention
from niroo_api.models import Candidate, HireProject, OutboundMessage, PendingAction, PoolEntry
from niroo_api.services.context import Actor, Ctx

from ..conftest import Flow, service_headers

pytestmark = pytest.mark.integration


async def outbound(flow: Flow, biz: str, kind: str) -> list[OutboundMessage]:
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        return list(
            (
                await session.scalars(
                    select(OutboundMessage)
                    .where(OutboundMessage.kind == kind)
                    .order_by(OutboundMessage.created_at)
                )
            ).all()
        )


async def job(flow: Flow, run: Any, after: timedelta) -> dict[str, int]:
    async with tenant_session(flow.runtime.sessionmaker, SYSTEM_TENANT) as session:
        ctx = Ctx(
            session=session,
            rt=flow.runtime,
            actor=Actor("system", run.__name__, "Niroo"),
            now=datetime.now(UTC) + after,
        )
        result: dict[str, int] = await run(ctx)
        return result


async def enable_pool(flow: Flow, headers: dict[str, str]) -> None:
    current = await flow.http.get("/v1/business", headers=headers)
    patched = await flow.http.patch(
        "/v1/business",
        json={"pool_enabled": True},
        headers={**headers, "If-Match": current.headers["etag"]},
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["pool_enabled"] is True


async def rejected(flow: Flow, headers: dict[str, str], code: str, name: str) -> tuple[str, str]:
    candidate_id, token, _ = await flow.screen(code, name)
    decided = await flow.http.post(
        f"/v1/candidates/{candidate_id}/decisions", json={"type": "reject"}, headers=headers
    )
    assert decided.status_code == 201, decided.text
    return candidate_id, token


async def test_pool_is_off_by_default_and_needs_its_own_consent(flow: Flow) -> None:
    biz, headers = await flow.business("usr_pool_off")
    _, code = await flow.published(headers)
    candidate_id, token = await rejected(flow, headers, code, "Kian Ahmadi")
    assert await outbound(flow, biz, "pool_offer") == []
    page = (await flow.http.get(f"/v1/public/candidates/{token}")).json()
    assert page["pool_offer"] is False
    assert page["pool_until"] is None
    refused = await flow.http.post(
        f"/internal/v1/candidates/{candidate_id}/pool",
        json={"join": True},
        headers=service_headers("niroo-chat", biz),
    )
    assert refused.status_code == 409
    assert refused.json()["detail"] == (
        "This business isn't keeping a talent pool for this application."
    )
    assert (await flow.http.get("/v1/pool", headers=headers)).json() == []


async def test_rejected_candidates_join_and_are_invited_to_the_next_opening(flow: Flow) -> None:
    biz, headers = await flow.business("usr_pool")
    await enable_pool(flow, headers)
    first_hire, code = await flow.published(headers)
    candidate_id, token = await rejected(flow, headers, code, "Mina Rahimi")
    offers = await outbound(flow, biz, "pool_offer")
    assert len(offers) == 1
    assert offers[0].candidate_id == candidate_id
    assert offers[0].text.startswith(
        "One more question, separate from this application: may Café Naranj keep your answers"
    )
    assert [b["data"] for b in offers[0].buttons[0]] == ["pool:yes", "pool:no"]
    page = (await flow.http.get(f"/v1/public/candidates/{token}")).json()
    assert page["pool_offer"] is True
    joined = await flow.http.post(
        f"/internal/v1/candidates/{candidate_id}/pool",
        json={"join": True},
        headers=service_headers("niroo-chat", biz),
    )
    assert joined.status_code == 200, joined.text
    body = joined.json()
    assert body["member"] is True
    assert body["business_name"] == "Café Naranj"
    until = datetime.fromisoformat(body["expires_at"])
    assert timedelta(days=364) < until - datetime.now(UTC) <= timedelta(days=365)
    page = (await flow.http.get(f"/v1/public/candidates/{token}")).json()
    assert page["pool_offer"] is False
    assert page["pool_until"] is not None
    members = (await flow.http.get("/v1/pool", headers=headers)).json()
    assert [(m["display_name"], m["role_title"], m["city"], m["band"]) for m in members] == [
        ("Mina R.", "Barista", "Shiraz", "strong")
    ]
    assert members[0]["source_hire_id"] == first_hire
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        entry = await session.scalar(select(PoolEntry))
        assert entry is not None
        assert entry.consent_ref.startswith("niroo:cns_")

    await flow.pay(headers)
    await flow.pay(headers)
    second = await flow.intake(headers)
    cards = (await flow.http.get("/v1/approvals", headers=headers)).json()
    invite = next(c for c in cards if c["action"] == "pool_invite")
    assert invite["hire_id"] == second["hire_id"]
    assert invite["summary"] == (
        "Invite 1 person from your talent pool to “Barista” before anyone else: Mina R."
    )
    assert invite["payload"]["entry_ids"] == [members[0]["id"]]
    early = await flow.decide(headers, invite["id"])
    assert early.status_code == 200, early.text
    assert await outbound(flow, biz, "pool_invite") == []
    published = await flow.decide(headers, second["pending_action_id"])
    assert published.status_code == 200, published.text
    links = (await flow.http.get(f"/v1/hires/{second['hire_id']}/links", headers=headers)).json()
    new_code = next(link["code"] for link in links if link["kind"] == "web")
    invites = await outbound(flow, biz, "pool_invite")
    assert len(invites) == 1
    assert invites[0].candidate_id == candidate_id
    assert invites[0].text == (
        "Hi Mina, Café Naranj has a new opening for “Barista”, and you asked to hear about "
        f"their openings. If you're interested, it's a 3-minute chat: http://niroo.test/j/{new_code}"
    )
    assert invites[0].sms_fallback is True
    members = (await flow.http.get("/v1/pool", headers=headers)).json()
    assert members[0]["last_invited_at"] is not None
    activity = (await flow.http.get("/v1/activity", headers=headers)).json()
    kinds = [a["kind"] for a in activity["items"]]
    assert {"pool_joined", "pool_invite_deferred", "pool_invited"} <= set(kinds)

    await flow.pay(headers)
    third = await flow.intake(headers)
    cards = (await flow.http.get("/v1/approvals", headers=headers)).json()
    assert not [c for c in cards if c["action"] == "pool_invite" and c["status"] == "pending"]
    assert third["pending_action_id"]


async def test_a_declined_invite_card_is_not_offered_again(flow: Flow) -> None:
    biz, headers = await flow.business("usr_pool_no")
    await enable_pool(flow, headers)
    _, code = await flow.published(headers)
    _, token = await rejected(flow, headers, code, "Bahar Sadeghi")
    await flow.http.post(f"/v1/public/candidates/{token}/pool", json={"join": True})
    await flow.pay(headers)
    await flow.pay(headers)
    second = await flow.intake(headers)
    cards = (await flow.http.get("/v1/approvals", headers=headers)).json()
    invite = next(c for c in cards if c["action"] == "pool_invite")
    declined = await flow.decide(headers, invite["id"], "reject")
    assert declined.status_code == 200, declined.text
    current = await flow.http.get(f"/v1/hires/{second['hire_id']}", headers=headers)
    edited = await flow.http.patch(
        f"/v1/hires/{second['hire_id']}",
        json={"start": "Next week"},
        headers={**headers, "If-Match": current.headers["etag"]},
    )
    assert edited.status_code == 200, edited.text
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        statuses = list(
            await session.scalars(
                select(PendingAction.status).where(
                    PendingAction.hire_id == second["hire_id"],
                    PendingAction.action == "pool_invite",
                )
            )
        )
    assert statuses == ["rejected"]
    stale = await flow.decide(headers, second["pending_action_id"])
    assert stale.status_code == 409
    cards = (await flow.http.get("/v1/approvals", headers=headers)).json()
    fresh = next(
        c
        for c in cards
        if c["action"] == "publish" and c["hire_id"] == second["hire_id"] and c["can_decide"]
    )
    published = await flow.decide(headers, fresh["id"])
    assert published.status_code == 200, published.text
    assert await outbound(flow, biz, "pool_invite") == []


async def test_leaving_unsubscribing_and_owner_removal_end_membership(flow: Flow) -> None:
    _, headers = await flow.business("usr_pool_leave")
    await enable_pool(flow, headers)
    _, code = await flow.published(headers)
    candidate_id, token = await rejected(flow, headers, code, "Arash Kamali")
    joined = await flow.http.post(f"/v1/public/candidates/{token}/pool", json={"join": True})
    assert joined.status_code == 200, joined.text
    left = await flow.http.post(f"/v1/public/candidates/{token}/pool", json={"join": False})
    assert left.json() == {"member": False, "business_name": "Café Naranj", "expires_at": None}
    assert (await flow.http.get("/v1/pool", headers=headers)).json() == []
    await flow.http.post(f"/v1/public/candidates/{token}/pool", json={"join": True})
    stopped = await flow.http.post(f"/v1/public/candidates/{token}/unsubscribe")
    assert stopped.status_code == 200, stopped.text
    assert (await flow.http.get("/v1/pool", headers=headers)).json() == []
    again = await flow.http.post(f"/v1/public/candidates/{token}/pool", json={"join": True})
    assert again.status_code == 409

    still_in, still_token, _ = await flow.screen(code, "Nima Farhadi")
    early = await flow.http.post(f"/v1/public/candidates/{still_token}/pool", json={"join": True})
    assert early.status_code == 409
    page = (await flow.http.get(f"/v1/public/candidates/{still_token}")).json()
    assert page["pool_offer"] is False
    assert still_in

    other_id, other_token = await rejected(flow, headers, code, "Leila Moradi")
    await flow.http.post(f"/v1/public/candidates/{other_token}/pool", json={"join": True})
    members = (await flow.http.get("/v1/pool", headers=headers)).json()
    assert [m["candidate_id"] for m in members] == [other_id]
    removed = await flow.http.delete(f"/v1/pool/{members[0]['id']}", headers=headers)
    assert removed.status_code == 204
    assert (await flow.http.get("/v1/pool", headers=headers)).json() == []
    missing = await flow.http.delete(f"/v1/pool/{members[0]['id']}", headers=headers)
    assert missing.status_code == 404
    assert candidate_id != other_id


async def test_pool_members_outlive_retention_until_their_consent_ends(flow: Flow) -> None:
    biz, headers = await flow.business("usr_pool_keep")
    await enable_pool(flow, headers)
    hire_id, code = await flow.published(headers)
    member_id, member_token = await rejected(flow, headers, code, "Sahar Jafari")
    other_id, _ = await rejected(flow, headers, code, "Omid Tehrani")
    await flow.http.post(f"/v1/public/candidates/{member_token}/pool", json={"join": True})
    cancelled = await flow.http.post(f"/v1/hires/{hire_id}/cancel", headers=headers)
    assert cancelled.status_code == 200, cancelled.text

    kept = await job(flow, retention, timedelta(days=200))
    assert kept["candidates_erased"] >= 1
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        left = set(await session.scalars(select(Candidate.id)))
    assert left == {member_id}

    ended = await job(flow, retention, timedelta(days=370))
    assert ended["pool_entries_expired"] >= 1
    assert ended["candidates_erased"] >= 1
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        assert list(await session.scalars(select(Candidate.id))) == []
        assert list(await session.scalars(select(PoolEntry.id))) == []
    assert other_id != member_id


async def test_always_on_roles_stay_open_with_a_monthly_shortlist(flow: Flow) -> None:
    biz, headers = await flow.business("usr_always_on")
    hire_id, code = await flow.published(headers)
    current = await flow.http.get(f"/v1/hires/{hire_id}", headers=headers)
    refused = await flow.http.patch(
        f"/v1/hires/{hire_id}",
        json={"always_on": True},
        headers={**headers, "If-Match": current.headers["etag"]},
    )
    assert refused.status_code == 402
    assert refused.json()["product"] == "plus"
    await flow.pay(headers, "plus")
    current = await flow.http.get(f"/v1/hires/{hire_id}", headers=headers)
    patched = await flow.http.patch(
        f"/v1/hires/{hire_id}",
        json={"always_on": True},
        headers={**headers, "If-Match": current.headers["etag"]},
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["always_on"] is True
    await flow.screen(code, "Reza Hosseini")
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        hire = await session.get(HireProject, hire_id)
        assert hire is not None
        assert hire.expires_at is not None
        first_expiry = hire.expires_at
    late = first_expiry - datetime.now(UTC) + timedelta(minutes=5)

    await flow.pay(headers, "plus")
    result = await job(flow, deadline, late)
    assert result["renewed"] == 1
    hire_now = (await flow.http.get(f"/v1/hires/{hire_id}", headers=headers)).json()
    assert hire_now["state"] == "shortlist_ready"
    assert datetime.fromisoformat(hire_now["expires_at"]) == first_expiry + timedelta(days=30)
    renewed = await outbound(flow, biz, "always_on_renewed")
    assert renewed[0].text.startswith("“Barista” is always on: the ad stays open until ")
    assert "Nobody new" not in renewed[0].text
    assert len(await outbound(flow, biz, "shortlist_ready")) == 1

    await flow.pay(headers, "plus")
    quiet = await job(flow, deadline, late + timedelta(days=30))
    assert quiet["renewed"] == 1
    renewed = await outbound(flow, biz, "always_on_renewed")
    assert renewed[-1].text.endswith("Nobody new finished the chat this month.")
    assert len(await outbound(flow, biz, "shortlist_ready")) == 1

    current = await flow.http.get(f"/v1/hires/{hire_id}", headers=headers)
    off = await flow.http.patch(
        f"/v1/hires/{hire_id}",
        json={"always_on": False},
        headers={**headers, "If-Match": current.headers["etag"]},
    )
    assert off.json()["always_on"] is False
    closed = await job(flow, deadline, late + timedelta(days=61))
    assert closed["closed"] >= 1
    assert closed["renewed"] == 0
    final = (await flow.http.get(f"/v1/hires/{hire_id}", headers=headers)).json()
    assert final["state"] == "completed"
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        cards = list(await session.scalars(select(PendingAction.status)))
    assert "pending" not in cards


async def test_always_on_cannot_renew_after_plus_expires(flow: Flow) -> None:
    biz, headers = await flow.business("usr_one_month")
    hire_id, _ = await flow.published(headers)
    await flow.pay(headers, "plus")
    path = f"/v1/hires/{hire_id}"
    current = await flow.http.get(path, headers=headers)
    enabled = await flow.http.patch(
        path,
        json={"always_on": True},
        headers={**headers, "If-Match": current.headers["etag"]},
    )
    assert enabled.status_code == 200
    result = await job(flow, deadline, timedelta(days=31))
    assert result["renewed"] == 0
    assert result["closed"] == 1
    assert not await outbound(flow, biz, "always_on_renewed")
    assert (await flow.http.get(path, headers=headers)).json()["state"] == "completed"
