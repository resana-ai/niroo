from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from niroo_api.db import SYSTEM_TENANT, tenant_session
from niroo_api.models import HireProject, Interview, OutboundMessage, ScreeningSession
from niroo_api.services import sweeps
from niroo_api.services.context import Actor, Ctx
from niroo_common.ids import new_id
from niroo_domain import scheduling
from niroo_domain.jalali import TEHRAN

from ..conftest import Flow, service_headers

pytestmark = pytest.mark.integration


async def sweep(flow: Flow, after: timedelta) -> dict[str, int]:
    async with tenant_session(flow.runtime.sessionmaker, SYSTEM_TENANT) as session:
        ctx = Ctx(
            session=session,
            rt=flow.runtime,
            actor=Actor("system", "sweeps", "Niroo"),
            now=datetime.now(UTC) + after,
        )
        return await sweeps.run_all(ctx)


async def sent(flow: Flow, tenant: str) -> list[str]:
    async with tenant_session(flow.runtime.sessionmaker, tenant) as session:
        rows = await session.scalars(
            select(OutboundMessage.kind)
            .where(OutboundMessage.tenant_id == tenant)
            .order_by(OutboundMessage.created_at)
        )
        return list(rows)


async def test_unanswered_approvals_are_reminded_then_the_project_pauses(flow: Flow) -> None:
    biz, headers = await flow.business()
    hire_id, code = await flow.published(headers)
    await flow.screen(code, "Sara Karimi")
    card = await flow.http.post(
        f"/v1/hires/{hire_id}/publications", json={"channel": "own_bale"}, headers=headers
    )
    assert card.status_code == 201, card.text
    await sweep(flow, timedelta(hours=5))
    await sweep(flow, timedelta(hours=5))
    assert (await sent(flow, biz)).count("approval_reminder") == 1
    await sweep(flow, timedelta(hours=25))
    assert (await sent(flow, biz)).count("approval_reminder") == 2
    result = await sweep(flow, timedelta(hours=73))
    assert result["approval_reminders"] >= 1
    kinds = await sent(flow, biz)
    assert "project_paused" in kinds
    assert "reviewing" in kinds
    hire = (await flow.http.get(f"/v1/hires/{hire_id}", headers=headers)).json()
    assert hire["state"] == "paused"


async def test_unfinished_chats_get_one_nudge_then_close(flow: Flow) -> None:
    biz, headers = await flow.business()
    _, code = await flow.published(headers)
    candidate_id = (await flow.apply(code, "Ali Mohammadi"))["conversation"].split(":", 1)[1]
    consent = await flow.http.post(
        f"/internal/v1/candidates/{candidate_id}/consent",
        json={"granted": True},
        headers=service_headers("niroo-agent", biz),
    )
    assert consent.status_code == 200, consent.text
    await sweep(flow, timedelta(hours=25))
    await sweep(flow, timedelta(hours=26))
    assert (await sent(flow, biz)).count("session_reminder") == 1
    await sweep(flow, timedelta(days=8))
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        state = await session.scalar(
            select(ScreeningSession.state).where(ScreeningSession.candidate_id == candidate_id)
        )
    assert state == "abandoned"


async def test_screened_candidates_hear_that_the_owner_is_still_reviewing(flow: Flow) -> None:
    biz, headers = await flow.business()
    _, code = await flow.published(headers)
    await flow.screen(code, "Mina Radan")
    await sweep(flow, timedelta(hours=10))
    assert "reviewing" not in await sent(flow, biz)
    await sweep(flow, timedelta(hours=73))
    await sweep(flow, timedelta(hours=80))
    assert (await sent(flow, biz)).count("reviewing") == 1


async def test_interviews_get_reminders_and_an_outcome_question(flow: Flow) -> None:
    biz, headers = await flow.business()
    _, code = await flow.published(headers)
    candidate_id, _, _ = await flow.screen(code, "Sara Karimi")
    starts = (datetime.now(UTC) + timedelta(days=3)).replace(minute=0, second=0, microsecond=0)
    booked = await flow.http.post(
        "/v1/interviews",
        json={"candidate_id": candidate_id, "starts_at": starts.isoformat(), "place": "Café"},
        headers=headers,
    )
    assert booked.status_code == 201, booked.text
    until_start = starts - datetime.now(UTC)
    for due in scheduling.reminder_times(starts, now=datetime.now(UTC)):
        await sweep(flow, due - datetime.now(UTC) + timedelta(minutes=1))
    kinds = await sent(flow, biz)
    assert kinds.count("reminder") == 2
    assert kinds.count("interview_reminder") == 2
    await sweep(flow, until_start - timedelta(minutes=10))
    assert (await sent(flow, biz)).count("reminder") == 2
    await sweep(flow, until_start + timedelta(hours=2))
    await sweep(flow, until_start + timedelta(hours=3))
    assert (await sent(flow, biz)).count("interview_outcome") == 1


async def test_unpicked_interview_times_are_reminded_then_expire(flow: Flow) -> None:
    biz, headers = await flow.business()
    hire_id, code = await flow.published(headers)
    candidate_id, _, _ = await flow.screen(code, "Reza Ahmadi")
    slot = (datetime.now(UTC) + timedelta(days=4)).replace(minute=0, second=0, microsecond=0)
    interview_id = new_id("int")
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        session.add(
            Interview(
                id=interview_id,
                tenant_id=biz,
                business_id=biz,
                hire_id=hire_id,
                candidate_id=candidate_id,
                status="proposed",
                proposed_at=datetime.now(UTC),
                proposed_slots=[
                    {
                        "starts_at": slot.isoformat(),
                        "ends_at": (slot + timedelta(minutes=30)).isoformat(),
                    }
                ],
            )
        )
    await sweep(flow, timedelta(hours=25))
    assert "pick_reminder" in await sent(flow, biz)
    await sweep(flow, timedelta(hours=49))
    assert "invite_expired" in await sent(flow, biz)
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        interview = await session.get(Interview, interview_id)
        assert interview is not None
        assert interview.status == "expired"


async def test_completed_hires_get_one_survey_and_owners_a_daily_digest(flow: Flow) -> None:
    biz, headers = await flow.business()
    hire_id, code = await flow.published(headers)
    await flow.screen(code, "Sara Karimi")
    await sweep(flow, timedelta(hours=1))
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        hire = await session.get(HireProject, hire_id)
        assert hire is not None
        hire.state = "completed"
        hire.completed_at = datetime.now(UTC)
    await sweep(flow, timedelta(hours=25))
    await sweep(flow, timedelta(hours=26))
    kinds = await sent(flow, biz)
    assert kinds.count("survey") == 1
    assert kinds.count("daily_digest") <= 2


def next_morning(hour: int, minute: int) -> timedelta:
    now = datetime.now(UTC)
    local = now.astimezone(TEHRAN)
    target = (local + timedelta(days=1)).replace(hour=hour, minute=minute, second=0, microsecond=0)
    return target - now


async def test_new_strong_candidates_arrive_as_one_morning_card(flow: Flow) -> None:
    biz, headers = await flow.business()
    hire_id, code = await flow.published(headers)
    for name in ("Sara Karimi", "Ali Mohammadi", "Mina Radan"):
        await flow.screen(code, name)
    built = await flow.http.post(
        f"/internal/v1/hires/{hire_id}/shortlist/build",
        headers=service_headers("niroo-agent", biz),
    )
    assert built.status_code == 200, built.text
    await sweep(flow, next_morning(9, 30))
    assert (await sent(flow, biz)).count("shortlist_ready") == 1
    await flow.screen(code, "Parisa Noori")
    await sweep(flow, next_morning(9, 45))
    assert (await sent(flow, biz)).count("shortlist_ready") == 1
    await sweep(flow, next_morning(10, 30))
    await sweep(flow, next_morning(11, 0))
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        cards = list(
            await session.scalars(
                select(OutboundMessage.text)
                .where(OutboundMessage.kind == "shortlist_ready")
                .order_by(OutboundMessage.created_at)
            )
        )
    assert len(cards) == 2
    assert "1 new strong candidate" in cards[-1]
    assert "Parisa N." in cards[-1]
    assert "Sara K." not in cards[-1]
    shortlist = (await flow.http.get(f"/v1/hires/{hire_id}/shortlist", headers=headers)).json()
    assert "Parisa N." in [i["display_name"] for i in shortlist["items"]]


async def test_quorum_counts_all_active_hires_in_one_query(flow: Flow) -> None:
    from typing import Any

    from sqlalchemy import event

    from niroo_api.models import Business

    from .test_search import stock

    biz, _ = await flow.business("usr_quorum_batch")
    await stock(flow.runtime, biz, 125)
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        business = await session.get_one(Business, biz)
        ctx = Ctx(
            session=session, rt=flow.runtime, actor=Actor("system", "sweeps"), business=business
        )
        queries: list[str] = []

        def record(_conn: Any, _cursor: Any, statement: str, *_: Any) -> None:
            queries.append(statement)

        connection = (await session.connection()).sync_connection
        event.listen(connection, "before_cursor_execute", record)
        try:
            assert await sweeps.quorum(ctx) == 0
        finally:
            event.remove(connection, "before_cursor_execute", record)
        assert len(queries) == 1
