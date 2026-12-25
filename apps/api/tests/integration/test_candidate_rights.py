from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, update

from niroo_api.db import SYSTEM_TENANT, tenant_session
from niroo_api.jobs.replace_link import replace
from niroo_api.models import AbuseReport, Candidate, Handoff, OutboundMessage, PendingAction
from niroo_api.services.context import SYSTEM, Ctx

from ..conftest import STRONG_REPLIES_FA, Flow, owner_headers, service_headers, solved_captcha

pytestmark = pytest.mark.integration


async def outbound(flow: Flow, biz: str, kind: str) -> list[OutboundMessage]:
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        return list(
            (
                await session.scalars(select(OutboundMessage).where(OutboundMessage.kind == kind))
            ).all()
        )


async def test_adding_a_person_again_never_breaks_the_link_they_have(flow: Flow) -> None:
    biz, headers = await flow.business("usr_same_link")
    hire_id, code = await flow.published(headers)
    phone = "09121239876"
    applied = await flow.apply(code, "Negar Salehi", phone=phone)
    page = f"/v1/public/candidates/{applied['candidate_token']}"
    assert (await flow.http.get(page)).status_code == 200

    again = await flow.http.post(
        f"/v1/hires/{hire_id}/candidates",
        json={"name": "Negar Salehi", "phone": phone},
        headers=headers,
    )
    assert again.status_code == 201, again.text
    assert (await flow.http.get(page)).status_code == 200, "added by the owner"
    forwarded = await flow.http.post(
        f"/v1/hires/{hire_id}/forwards",
        data={"name": "Negar Salehi", "phone": phone},
        headers=headers,
    )
    assert forwarded.status_code == 201, forwarded.text
    assert (await flow.http.get(page)).status_code == 200, "forwarded by the owner"

    candidate_id = applied["conversation"].split(":", 1)[1]
    asked = await flow.http.post(
        f"/internal/v1/candidates/{candidate_id}/token",
        headers=service_headers("niroo-agent", biz),
    )
    assert asked.json()["token"] == applied["candidate_token"]


async def row(flow: Flow, biz: str, candidate_id: str) -> dict[str, object]:
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        found = await session.get(Candidate, candidate_id)
        assert found is not None
        return {c.name: getattr(found, c.name) for c in Candidate.__table__.columns}


async def test_a_known_phone_number_gives_a_second_person_nothing(flow: Flow) -> None:
    biz, headers = await flow.business("usr_same_phone")
    _, code = await flow.published(headers)
    phone = "09121230001"
    first = await flow.apply(code, "Negar Salehi", phone=phone)
    first_id = first["conversation"].split(":", 1)[1]
    before = await row(flow, biz, first_id)

    fresh = await flow.apply(code, "Reza Ahmadi", phone="09121230002")
    second = await flow.apply(code, "Omid Tavakoli", phone=phone)
    assert set(second) == set(fresh)
    assert second["resumed"] is fresh["resumed"] is False
    assert second["candidate_token"] != first["candidate_token"]
    assert second["conversation"] != first["conversation"]
    assert "Negar" not in str(second)
    mine = (await flow.http.get(f"/v1/public/candidates/{second['candidate_token']}")).json()
    new = (await flow.http.get(f"/v1/public/candidates/{fresh['candidate_token']}")).json()
    assert mine == {**new, "display_name": "Omid T."}

    second_id = second["conversation"].split(":", 1)[1]
    agent = service_headers("niroo-agent", biz)
    seen = [
        (await flow.http.get(f"/internal/v1/candidates/{c}/context", headers=agent)).json()
        for c in (second_id, fresh["conversation"].split(":", 1)[1])
    ]
    assert seen[0]["candidate"]["has_phone"] is seen[1]["candidate"]["has_phone"] is True
    named = await flow.http.post(
        f"/internal/v1/candidates/{second_id}/name",
        json={"name": "Omid Tavakoli", "phone": phone},
        headers=agent,
    )
    assert named.status_code == 200, named.text
    gone = await flow.http.post(f"/v1/public/candidates/{second['candidate_token']}/withdraw")
    assert gone.status_code == 200, gone.text

    assert await row(flow, biz, first_id) == before
    page = await flow.http.get(f"/v1/public/candidates/{first['candidate_token']}")
    assert page.json()["status"] == "new"
    notes = (await flow.http.get(f"/v1/candidates/{second_id}", headers=headers)).json()["notes"]
    assert len(notes) == 1
    assert "same phone number" in notes[0]["body"]


async def test_a_leaked_link_is_replaced_on_purpose_and_dies_with_the_person(flow: Flow) -> None:
    biz, headers = await flow.business("usr_leaked_link")
    _, code = await flow.published(headers)
    applied = await flow.apply(code, "Negar Salehi", phone="09121230003")
    candidate_id = applied["conversation"].split(":", 1)[1]
    old = f"/v1/public/candidates/{applied['candidate_token']}"
    async with tenant_session(flow.runtime.sessionmaker, SYSTEM_TENANT) as session:
        ctx = Ctx(session=session, rt=flow.runtime, actor=SYSTEM, now=datetime.now(UTC))
        assert await replace(ctx, candidate_id) == {"replaced": 1, "sent": 1}
    assert (await flow.http.get(old)).status_code == 410
    [message] = await outbound(flow, biz, "new_link")
    token = message.text.rsplit("/c/", 1)[1]
    new = f"/v1/public/candidates/{token}"
    assert (await flow.http.get(new)).status_code == 200
    asked = await flow.http.post(
        f"/internal/v1/candidates/{candidate_id}/token", headers=service_headers("niroo-agent", biz)
    )
    assert asked.json()["token"] == token
    erased = await flow.http.delete(f"/v1/candidates/{candidate_id}", headers=headers)
    assert erased.is_success, erased.text
    assert (await flow.http.get(new)).status_code == 410


async def test_candidate_status_page_and_withdraw(flow: Flow) -> None:
    _, headers = await flow.business("usr_withdraw")
    hire_id, code = await flow.published(headers)
    candidate_id, token, biz = await flow.screen(code, "Negar Salehi")
    page = (await flow.http.get(f"/v1/public/candidates/{token}")).json()
    assert page["status"] == "screened"
    assert page["status_text"] == "Your answers are in and being reviewed"
    assert page["display_name"] == "Negar S."
    assert page["can_withdraw"] is True
    assert page["business_name"] == "Café Naranj"
    withdrawn = await flow.http.post(f"/v1/public/candidates/{token}/withdraw")
    assert withdrawn.status_code == 200, withdrawn.text
    told = await outbound(flow, biz, "candidate_withdrew")
    assert told[0].text == "Negar S. withdrew from “Barista”."
    listing = (await flow.http.get(f"/v1/hires/{hire_id}/candidates", headers=headers)).json()
    row = next(c for c in listing["items"] if c["id"] == candidate_id)
    assert row["status"] == "withdrawn"
    unknown = await flow.http.get("/v1/public/candidates/not-a-token")
    assert unknown.status_code == 410


async def test_candidate_can_erase_their_data_with_an_sms_code(flow: Flow) -> None:
    biz, headers = await flow.business("usr_erase")
    hire_id, code = await flow.published(headers)
    applied = await flow.apply(code, "Parham Nik", phone="0912 345 6789")
    token = applied["candidate_token"]
    requested = await flow.http.post(
        f"/v1/public/candidates/{token}/data-request", json={"kind": "erase"}
    )
    assert requested.status_code == 201, requested.text
    otp = requested.json()
    assert otp["masked_phone"] == "0912•••6789"
    wrong = await flow.http.post(
        f"/v1/public/candidates/{token}/data-request/verify",
        json={"otp_id": otp["otp_id"], "code": "000000", "kind": "erase"},
    )
    assert wrong.status_code == 422
    assert wrong.json()["code"] == "NIROO_OTP_INVALID"
    assert wrong.json()["detail"] == "That code isn't right."
    sent = flow.siblings.codes[-1]
    assert sent["phone"] == "+989123456789"
    assert sent["purpose"] == "niroo.dsr"
    erased = await flow.http.post(
        f"/v1/public/candidates/{token}/data-request/verify",
        json={"otp_id": otp["otp_id"], "code": sent["code"], "kind": "erase"},
    )
    assert erased.status_code == 200, erased.text
    assert erased.json()["erased"] is True
    gone = await flow.http.get(f"/v1/public/candidates/{token}")
    assert gone.status_code == 410
    listing = (await flow.http.get(f"/v1/hires/{hire_id}/candidates", headers=headers)).json()
    assert listing["items"] == []
    activity = (await flow.http.get("/v1/activity", headers=headers)).json()
    erased_items = [a for a in activity["items"] if a["kind"] == "candidate_erased"]
    assert erased_items[0]["summary"] == "A candidate's data was deleted at their own request"
    assert biz


async def test_suspicious_ad_report_lands_in_ops(flow: Flow) -> None:
    biz, headers = await flow.business("usr_report")
    hire_id, code = await flow.published(headers)
    challenge = (await flow.http.get("/v1/public/captcha")).json()["challenge"]
    reported = await flow.http.post(
        "/v1/public/reports",
        json={"code": code, "reason": "asks_money", "captcha": solved_captcha(challenge)},
    )
    assert reported.status_code == 201, reported.text
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        rows = (await session.scalars(select(AbuseReport))).all()
    assert [r.hire_id for r in rows] == [hire_id]
    suspended = await flow.http.post(
        f"/v1/ops/businesses/{biz}/suspend",
        json={"reason": "Reported for asking for money"},
        headers=owner_headers("usr_ops", scope="niroo.ops"),
    )
    assert suspended.status_code == 200, suspended.text
    blocked = await flow.http.post("/v1/hires", json={"text": "I need a waiter"}, headers=headers)
    assert blocked.status_code in {402, 403}


async def test_candidate_questions_reach_the_owner_and_get_answered(flow: Flow) -> None:
    biz, headers = await flow.business("usr_faq")
    hire_id, code = await flow.published(headers)
    applied = await flow.apply(code, "Kaveh Rahimi")
    candidate_id = applied["conversation"].split(":", 1)[1]
    agent = service_headers("niroo-agent", biz)
    asked = await flow.http.post(
        f"/internal/v1/candidates/{candidate_id}/questions",
        json={"text": "Do you have parking?"},
        headers=agent,
    )
    assert asked.status_code == 201, asked.text
    again = await flow.http.post(
        f"/internal/v1/candidates/{candidate_id}/questions",
        json={"text": "Do you have parking?"},
        headers=agent,
    )
    assert again.json()["question_id"] == asked.json()["question_id"]
    pending = (
        await flow.http.get(f"/v1/hires/{hire_id}/candidate-questions", headers=headers)
    ).json()
    assert [q["text"] for q in pending] == ["Do you have parking?"]
    owner_card = (await outbound(flow, biz, "candidate_question"))[0]
    assert owner_card.text.startswith("A candidate asked something about “Barista”")
    assert owner_card.buttons[0][0]["text"] == "Answer"
    answered = await flow.http.post(
        f"/v1/candidate-questions/{asked.json()['question_id']}/answer",
        json={"answer": "Yes, behind the café", "add_to_fact_sheet": True},
        headers=headers,
    )
    assert answered.status_code == 200, answered.text
    sent = await outbound(flow, biz, "faq_answer")
    assert len(sent) == 1
    assert sent[0].text == (
        "The employer's answer to your question “Do you have parking?”: Yes, behind the café"
    )
    cards = (await flow.http.get("/v1/approvals", headers=headers)).json()
    assert any(c["action"] == "publish" and c["hire_id"] == hire_id for c in cards)


async def test_human_handoff_creates_an_urgent_owner_card(flow: Flow) -> None:
    biz, headers = await flow.business("usr_handoff")
    _, code = await flow.published(headers)
    applied = await flow.apply(code, "Bahar Shakeri")
    reviewed = await flow.http.post(
        f"/v1/public/candidates/{applied['candidate_token']}/human-review",
        json={"text": "I'd like to talk to the owner directly"},
    )
    assert reviewed.status_code == 201, reviewed.text
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        handoffs = (await session.scalars(select(Handoff))).all()
    assert len(handoffs) == 1
    owner_cards = [m for m in await outbound(flow, biz, "handoff") if m.recipient == "owner"]
    assert owner_cards
    assert owner_cards[0].urgent is True
    assert "“I'd like to talk to the owner directly”" in owner_cards[0].text


async def test_seventy_two_hours_of_silence_pauses_the_project(flow: Flow) -> None:
    biz, headers = await flow.business("usr_silent")
    hire_id, _ = await flow.published(headers)
    etag = (await flow.http.get(f"/v1/hires/{hire_id}/ad", headers=headers)).headers["ETag"]
    edited = await flow.http.put(
        f"/v1/hires/{hire_id}/ad",
        json={
            "change_note": "New version",
            "fact_sheet": {
                "extra": [{"question": "Is food provided?", "answer": "Lunch is on us"}]
            },
        },
        headers={**headers, "If-Match": etag},
    )
    assert edited.status_code == 200, edited.text
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        await session.execute(
            update(PendingAction)
            .where(PendingAction.hire_id == hire_id, PendingAction.status == "pending")
            .values(created_at=PendingAction.created_at - timedelta(hours=73))
        )
    swept = await flow.http.post(
        "/internal/v1/sweeps/run", headers=service_headers("niroo-agent", SYSTEM_TENANT)
    )
    assert swept.status_code == 200, swept.text
    hire = (await flow.http.get(f"/v1/hires/{hire_id}", headers=headers)).json()
    assert hire["state"] == "paused"
    assert hire["paused_from"] == "collecting"
    paused = await outbound(flow, biz, "project_paused")
    assert len(paused) == 1
    assert paused[0].text.startswith(
        "“Barista” was paused because there was no reply for 72 hours."
    )
    assert paused[0].buttons == [[{"text": "Resume", "data": f"resume:{hire_id}"}]]
    cards = (await flow.http.get("/v1/approvals", headers=headers)).json()
    assert all(c["status"] == "pending" for c in cards)
    resumed = await flow.http.post(f"/v1/hires/{hire_id}/resume", headers=headers)
    assert resumed.json()["state"] == "collecting"


async def test_persian_screening_answers_still_reach_the_shortlist(flow: Flow) -> None:
    biz, headers = await flow.business("usr_fa_screen")
    hire_id, code = await flow.published(headers)
    candidate_id, token, _ = await flow.screen(code, "سارا کریمی", replies=STRONG_REPLIES_FA)
    page = (await flow.http.get(f"/v1/public/candidates/{token}")).json()
    assert page["status"] == "screened"
    assert page["display_name"] == "سارا ک."
    detail = (await flow.http.get(f"/v1/candidates/{candidate_id}", headers=headers)).json()
    assert detail["band"] == "strong"
    reasons = [r["text"] for r in detail["assessment"]["reasons"]]
    assert "Has worked with an espresso machine" in reasons
    ack = await outbound(flow, biz, "ack")
    assert ack[0].text.startswith("Thanks for your time, سارا!")
    assert hire_id
