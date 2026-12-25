from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from niroo_api.db import tenant_session
from niroo_api.models import OutboundMessage

from ..conftest import Flow

pytestmark = pytest.mark.integration


def at(days: int, hour: int) -> str:
    base = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    return (base + timedelta(days=days)).replace(hour=hour).isoformat()


async def kinds(flow: Flow, tenant: str, candidate_id: str) -> list[str]:
    async with tenant_session(flow.runtime.sessionmaker, tenant) as session:
        rows = await session.scalars(
            select(OutboundMessage.kind)
            .where(OutboundMessage.candidate_id == candidate_id)
            .order_by(OutboundMessage.created_at)
        )
        return list(rows)


async def booked(flow: Flow) -> tuple[str, dict[str, str], str, str, dict[str, object]]:
    biz, headers = await flow.business()
    _, flow.code = await flow.published(headers)
    code = flow.code
    candidate_id, token, _ = await flow.screen(code, "Sara Karimi")
    created = await flow.http.post(
        "/v1/interviews",
        json={"candidate_id": candidate_id, "starts_at": at(3, 13), "kind": "video"},
        headers=headers,
    )
    assert created.status_code == 201, created.text
    return biz, headers, candidate_id, token, {**created.json(), "etag": created.headers["etag"]}


async def test_an_owner_books_moves_and_cancels_an_interview(flow: Flow) -> None:
    biz, headers, candidate_id, _, interview = await booked(flow)
    assert interview["status"] == "scheduled"
    candidate = (await flow.http.get(f"/v1/candidates/{candidate_id}", headers=headers)).json()
    assert candidate["status"] == "interview_scheduled"

    other_id, _, _ = await flow.screen(flow.code, "Ali Mohammadi")
    clash = await flow.http.post(
        "/v1/interviews",
        json={"candidate_id": other_id, "starts_at": interview["starts_at"]},
        headers=headers,
    )
    assert clash.status_code == 409
    assert clash.json()["code"] == "NIROO_SLOT_UNAVAILABLE"

    stale = await flow.http.patch(
        f"/v1/interviews/{interview['id']}",
        json={"starts_at": at(4, 13)},
        headers={**headers, "If-Match": '"999"'},
    )
    assert stale.status_code == 412
    moved = await flow.http.patch(
        f"/v1/interviews/{interview['id']}",
        json={"starts_at": at(4, 13), "meeting_url": "https://meet.example/abc", "kind": "video"},
        headers={**headers, "If-Match": str(interview["etag"])},
    )
    assert moved.status_code == 200, moved.text
    assert moved.json()["starts_at"] != interview["starts_at"]
    ics = await flow.http.get(f"/v1/interviews/{interview['id']}/ics", headers=headers)
    assert ics.status_code == 200
    assert "BEGIN:VEVENT" in ics.text

    cancelled = await flow.http.patch(
        f"/v1/interviews/{interview['id']}",
        json={"status": "cancelled"},
        headers={**headers, "If-Match": moved.headers["etag"]},
    )
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["status"] == "cancelled"
    candidate = (await flow.http.get(f"/v1/candidates/{candidate_id}", headers=headers)).json()
    assert candidate["status"] == "shortlisted"
    sent = await kinds(flow, biz, candidate_id)
    assert sent[sent.index("interview_scheduled") :] == [
        "interview_scheduled",
        "interview_moved",
        "interview_cancelled",
    ]


async def test_a_candidate_confirms_then_asks_for_new_times(flow: Flow) -> None:
    biz, headers, candidate_id, token, _ = await booked(flow)
    confirmed = await flow.http.post(f"/v1/public/candidates/{token}/interview/confirm")
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["status"] == "confirmed"
    again = await flow.http.post(f"/v1/public/candidates/{token}/interview/confirm")
    assert again.json()["status"] == "confirmed"

    no_hours = await flow.http.post(f"/v1/public/candidates/{token}/interview/reschedule")
    assert no_hours.status_code == 409
    availability = await flow.http.put(
        "/v1/settings/availability",
        json={"text": "Every day 9 am to 8 pm"},
        headers=headers,
    )
    assert availability.status_code == 200, availability.text
    for _ in range(2):
        asked = await flow.http.post(f"/v1/public/candidates/{token}/interview/reschedule")
        assert asked.status_code == 200, asked.text
        assert len(asked.json()["slots"]) >= 1
    limit = await flow.http.post(f"/v1/public/candidates/{token}/interview/reschedule")
    assert limit.status_code == 409
    assert limit.json()["code"] == "NIROO_RESCHEDULE_LIMIT"
    assert "reschedule" in await kinds(flow, biz, candidate_id)


async def test_a_candidate_can_cancel_their_interview(flow: Flow) -> None:
    _, headers, candidate_id, token, interview = await booked(flow)
    cancelled = await flow.http.post(f"/v1/public/candidates/{token}/interview/cancel")
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json() is None
    missing = await flow.http.post(f"/v1/public/candidates/{token}/interview/confirm")
    assert missing.status_code == 404
    candidate = (await flow.http.get(f"/v1/candidates/{candidate_id}", headers=headers)).json()
    assert candidate["status"] == "shortlisted"
    listing = (
        await flow.http.get("/v1/interviews", params={"status": "cancelled"}, headers=headers)
    ).json()
    assert [i["id"] for i in listing] == [interview["id"]]


async def test_a_no_show_returns_the_candidate_to_the_shortlist(flow: Flow) -> None:
    _, headers, candidate_id, _, interview = await booked(flow)
    outcome = await flow.http.post(
        f"/v1/interviews/{interview['id']}/outcome",
        json={"attended": False, "note": "Did not come or call"},
        headers=headers,
    )
    assert outcome.status_code == 200, outcome.text
    assert outcome.json()["status"] == "no_show"
    candidate = (await flow.http.get(f"/v1/candidates/{candidate_id}", headers=headers)).json()
    assert candidate["status"] == "shortlisted"
