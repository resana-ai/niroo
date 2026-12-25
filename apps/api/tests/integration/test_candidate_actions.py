import pytest
from sqlalchemy import select

from niroo_api.db import tenant_session
from niroo_api.models import OutboundMessage, ScreeningSession
from niroo_testkit import agent_headers

from ..conftest import Flow, service_headers

pytestmark = pytest.mark.integration


async def kinds(flow: Flow, tenant: str) -> list[str]:
    async with tenant_session(flow.runtime.sessionmaker, tenant) as session:
        rows = await session.scalars(
            select(OutboundMessage.kind).where(OutboundMessage.tenant_id == tenant)
        )
        return list(rows)


async def test_a_walk_in_gets_the_chat_link_after_approval(flow: Flow) -> None:
    biz, headers = await flow.business()
    hire_id, _ = await flow.published(headers)
    invalid = await flow.http.post(
        f"/v1/hires/{hire_id}/candidates",
        json={"name": "Hamed Rostami", "phone": "1234567890"},
        headers=headers,
    )
    assert invalid.status_code == 422
    added = await flow.http.post(
        f"/v1/hires/{hire_id}/candidates",
        json={"name": "Hamed Rostami", "phone": "09351234567"},
        headers=headers,
    )
    assert added.status_code == 201, added.text
    body = added.json()
    assert body["candidate"]["display_name"] == "Hamed R."
    assert "sms_link" not in await kinds(flow, biz)
    approved = await flow.decide(headers, body["pending_action_id"])
    assert approved.status_code == 200, approved.text
    assert "sms_link" in await kinds(flow, biz)
    again = await flow.http.post(
        f"/v1/hires/{hire_id}/candidates",
        json={"name": "Hamed Rostami", "phone": "+98 935 123 4567"},
        headers=headers,
    )
    assert again.status_code == 201, again.text
    assert again.json()["pending_action_id"] is None
    assert again.json()["candidate"]["id"] == body["candidate"]["id"]


async def test_notes_stay_private_and_messages_come_from_a_person(flow: Flow) -> None:
    biz, headers = await flow.business()
    _, code = await flow.published(headers)
    candidate_id, _, _ = await flow.screen(code, "Sara Karimi")
    note = await flow.http.post(
        f"/v1/candidates/{candidate_id}/notes",
        json={"body": "Call back after 6 pm"},
        headers=headers,
    )
    assert note.status_code == 201, note.text
    detail = (await flow.http.get(f"/v1/candidates/{candidate_id}", headers=headers)).json()
    assert [n["body"] for n in detail["notes"]] == ["Call back after 6 pm"]
    by_agent = await flow.http.post(
        f"/v1/candidates/{candidate_id}/messages",
        json={"text": "Hi"},
        headers=agent_headers("usr_owner", biz),
    )
    assert by_agent.status_code == 403
    assert by_agent.json()["code"] == "NIROO_REQUIRES_HUMAN"
    sent = await flow.http.post(
        f"/v1/candidates/{candidate_id}/messages",
        json={"text": "Could you come in on Saturday?"},
        headers=headers,
    )
    assert sent.status_code == 202, sent.text
    assert sent.json()["status"] == "queued"
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        text = await session.scalar(
            select(OutboundMessage.text).where(OutboundMessage.kind == "owner_message")
        )
    assert text is not None
    assert "Could you come in on Saturday?" in text
    transcript = await flow.http.get(f"/v1/candidates/{candidate_id}/transcript", headers=headers)
    assert transcript.status_code == 200


async def test_candidate_questions_reach_the_owner_once_and_can_join_the_ad(flow: Flow) -> None:
    biz, headers = await flow.business()
    hire_id, code = await flow.published(headers)
    agent = service_headers("niroo-agent", biz)
    first = (await flow.apply(code, "Ali Mohammadi"))["conversation"].split(":", 1)[1]
    second = (await flow.apply(code, "Mina Radan"))["conversation"].split(":", 1)[1]
    asked = await flow.http.post(
        f"/internal/v1/candidates/{first}/questions",
        json={"text": "Is there free staff food during the shift?"},
        headers=agent,
    )
    assert asked.status_code == 201, asked.text
    repeat = await flow.http.post(
        f"/internal/v1/candidates/{first}/questions",
        json={"text": "Is there free staff food during the shift?"},
        headers=agent,
    )
    assert repeat.json()["question_id"] == asked.json()["question_id"]
    similar = await flow.http.post(
        f"/internal/v1/candidates/{second}/questions",
        json={"text": "is there free food for staff during the shift"},
        headers=agent,
    )
    assert similar.status_code == 201, similar.text
    assert similar.json()["question_id"] != asked.json()["question_id"]
    assert (await kinds(flow, biz)).count("candidate_question") == 1
    pending = (
        await flow.http.get(f"/v1/hires/{hire_id}/candidate-questions", headers=headers)
    ).json()
    assert pending
    answered = await flow.http.post(
        f"/v1/candidate-questions/{asked.json()['question_id']}/answer",
        json={"answer": "Yes, one free meal per shift.", "add_to_fact_sheet": True},
        headers=headers,
    )
    assert answered.status_code == 200, answered.text
    ad = (await flow.http.get(f"/v1/hires/{hire_id}/ad", headers=headers)).json()
    assert "one free meal per shift" in str(ad["fact_sheet"])


async def test_names_phones_and_declined_consent(flow: Flow) -> None:
    biz, headers = await flow.business()
    _, code = await flow.published(headers)
    agent = service_headers("niroo-agent", biz)
    await flow.apply(code, "Sara Karimi", phone="09121112233")
    nameless = (await flow.apply(code, "Guest"))["conversation"].split(":", 1)[1]
    declined = await flow.http.post(
        f"/internal/v1/candidates/{nameless}/consent", json={"granted": False}, headers=agent
    )
    assert declined.status_code == 200, declined.text
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        step = await session.scalar(
            select(ScreeningSession.step).where(ScreeningSession.candidate_id == nameless)
        )
    assert step == "facts_only"
    named = await flow.http.post(
        f"/internal/v1/candidates/{nameless}/name",
        json={"name": "Parisa Noori", "phone": "09121112233"},
        headers=agent,
    )
    assert named.status_code == 200, named.text
    assert named.json()["display_name"] == "Parisa N."
    detail = (await flow.http.get(f"/v1/candidates/{nameless}", headers=headers)).json()
    assert detail["full_name"] == "Parisa Noori"
    # the number is kept as typed, as for anyone new, and the owner is told it is not proven
    assert detail["phone"] == "+989121112233"
    assert ["same phone number" in note["body"] for note in detail["notes"]] == [True]


async def test_a_persian_name_is_kept_as_the_candidate_wrote_it(flow: Flow) -> None:
    _, headers = await flow.business("usr_persian_name")
    hire_id, code = await flow.published(headers)
    applied = await flow.apply(code, "مائده  رئیسی")
    candidate_id = applied["conversation"].split(":", 1)[1]
    detail = await flow.http.get(f"/v1/candidates/{candidate_id}", headers=headers)
    assert detail.status_code == 200, detail.text
    assert detail.json()["full_name"] == "مائده رئیسی"
    listed = await flow.http.get(
        f"/v1/hires/{hire_id}/candidates", params={"q": "مايده"}, headers=headers
    )
    assert [c["id"] for c in listed.json()["items"]] == [candidate_id]
