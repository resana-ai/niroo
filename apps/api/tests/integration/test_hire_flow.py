import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator
from sqlalchemy import event as sa_event
from sqlalchemy import select
from sqlalchemy.engine import Engine

from niroo_api.db import SYSTEM_TENANT, tenant_session
from niroo_api.models import (
    ActivityItem,
    Business,
    HireProject,
    JobAd,
    OutboundMessage,
    OutboxEvent,
    PendingAction,
    ProjectCredit,
)
from niroo_common.contracts import PUBLIC
from niroo_common.ids import new_id

from ..conftest import (
    INTAKE_ANSWERS_FA,
    PERSIAN,
    STORY,
    STORY_FA,
    Flow,
    agent_headers,
    service_headers,
)

pytestmark = pytest.mark.integration
CONTRACTS = Path(__file__).parents[4] / "contracts/events"
VALIDATORS = {
    name: Draft202012Validator(
        json.loads((CONTRACTS / f"{name}.json").read_text()),
        format_checker=Draft202012Validator.FORMAT_CHECKER,
    )
    for name in PUBLIC
}


async def events(flow: Flow, tenant: str) -> list[dict[str, Any]]:
    async with tenant_session(flow.runtime.sessionmaker, SYSTEM_TENANT) as session:
        rows = (await session.scalars(select(OutboxEvent).order_by(OutboxEvent.created_at))).all()
    # a sent row keeps no copy of a person's data, and a file still to delete is not an event
    decoded = [json.loads(row.payload) for row in rows if row.payload]
    decoded = [event for event in decoded if "type" in event]
    for event in decoded:
        if event["type"] in VALIDATORS:
            VALIDATORS[event["type"]].validate(event)
    return [e for e in decoded if e.get("tenantid") == tenant]


async def test_story_intake_understands_the_first_message(flow: Flow) -> None:
    _, headers = await flow.business()
    response = await flow.http.post("/v1/hires", json={"text": STORY}, headers=headers)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["state"] == "intake"
    assert body["understood"]["role_title"] == "Barista"
    assert body["understood"]["city"] == "Shiraz"
    assert body["understood"]["area"] == "Zand Street"
    assert body["reply"] == "Got it: Barista, evening shift, Shiraz, Zand Street."
    assert body["next_question"]["id"] == "hours"
    assert body["next_question"]["text"] == "Which days, and from what time to what time?"
    assert body["questions_left"] == 3
    assert [line["author"] for line in body["transcript"]] == ["owner", "niroo", "niroo"]
    assert body["transcript"][0]["text"] == STORY
    assert body["transcript"][-1]["text"] == body["next_question"]["text"]


async def test_persian_story_is_still_understood(flow: Flow) -> None:
    _, headers = await flow.business("usr_fa_story")
    response = await flow.http.post("/v1/hires", json={"text": STORY_FA}, headers=headers)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["understood"]["role_title"] == "Barista"
    assert body["understood"]["city"] == "Shiraz"
    assert body["understood"]["area"] == "خیابان زند"
    assert body["reply"].startswith("Got it: Barista, evening shift, Shiraz")
    assert body["next_question"]["id"] == "hours"
    assert not PERSIAN.search(body["next_question"]["text"])


async def test_persian_answers_still_finish_the_intake(flow: Flow) -> None:
    _, headers = await flow.business("usr_fa_answers")
    body = await flow.intake(headers, STORY_FA, INTAKE_ANSWERS_FA)
    assert body["state"] == "awaiting_publish_approval"
    assert body["reply"].endswith("Please take a look and approve them.")
    labels = {row["label"]: row["value"] for row in body["summary"]}
    assert labels["Role"] == "Barista"
    assert labels["Days and hours"].startswith("Saturday to Wednesday, 16:00–22:00")
    assert labels["Experience"] == "At least 2 years of experience"


async def test_intake_conversation_survives_reloads_and_marks_refusals(flow: Flow) -> None:
    _, headers = await flow.business()
    created = await flow.http.post(
        "/v1/hires",
        json={"text": "I need a sales assistant, women only, under 30 years old"},
        headers=headers,
    )
    assert created.status_code == 201, created.text
    first = created.json()
    warned = [line for line in first["transcript"] if line["tone"] == "warning"]
    assert warned, first["transcript"]
    hire_id = first["hire_id"]
    assert "I won't put “women only”" in warned[0]["text"]
    answered = await flow.http.post(
        f"/v1/hires/{hire_id}/intake",
        json={"answer": "Saturday to Thursday, 9 to 5"},
        headers=headers,
    )
    assert answered.status_code == 200, answered.text
    reloaded = await flow.http.get(f"/v1/hires/{hire_id}", headers=headers)
    transcript = reloaded.json()["intake"]["transcript"]
    assert transcript[: len(first["transcript"])] == first["transcript"]
    assert {"author": "owner", "text": "Saturday to Thursday, 9 to 5", "tone": ""} in transcript
    assert transcript[-1]["author"] == "niroo"


async def seed_market(flow: Flow, role: str, city: str, count: int, province: str = "Fars") -> None:
    now = datetime.now(UTC)
    async with tenant_session(flow.runtime.sessionmaker, SYSTEM_TENANT) as session:
        for index in range(count):
            biz = new_id("biz")
            session.add(
                Business(
                    id=biz, tenant_id=biz, owner_user_id=f"usr_m{index}", name="Café", city=city
                )
            )
            await session.flush()
            hire = new_id("hire")
            low = (12 + index % 6) * 10_000_000
            session.add(
                HireProject(
                    id=hire,
                    tenant_id=biz,
                    business_id=biz,
                    role_title=role,
                    state="collecting",
                    needs={"city": city, "province": province},
                    created_by=f"usr_m{index}",
                    published_at=now - timedelta(days=1 + index),
                )
            )
            await session.flush()
            for version, status in ((1, "superseded"), (2, "approved")):
                session.add(
                    JobAd(
                        id=new_id("ad"),
                        tenant_id=biz,
                        hire_id=hire,
                        version=version,
                        status=status,
                        fact_sheet={
                            "business_name": "Café",
                            "role_title": role,
                            "salary_min_rial": low,
                            "salary_max_rial": low + 30_000_000,
                        },
                    )
                )


async def test_intake_ends_with_a_publish_card_and_salary_from_market(flow: Flow) -> None:
    await seed_market(flow, "Barista", "Shiraz", 8)
    await seed_market(flow, "باریستا", "شیراز", 8, province="فارس")
    _, headers = await flow.business()
    body = await flow.intake(headers)
    assert body["state"] == "awaiting_publish_approval"
    suggestion = body["salary_suggestion"]
    assert suggestion["sample_size"] >= 16
    assert suggestion["source"] == "niroo_ads"
    assert suggestion["sufficient"] is True
    assert suggestion["place"] == "Shiraz"
    assert suggestion["text"].startswith("Similar ads in Shiraz over the last 90 days offered")
    assert "M toman" in suggestion["text"]
    assert any(row["label"] for row in body["summary"])
    approvals = (await flow.http.get("/v1/approvals", headers=headers)).json()
    card = next(a for a in approvals if a["id"] == body["pending_action_id"])
    assert card["action"] == "publish"
    assert card["can_decide"] is True
    assert card["approval_request_id"] is None
    assert card["summary"] == "Publish the “Barista” ad (version 1)"
    ad = (await flow.http.get(f"/v1/hires/{body['hire_id']}/ad", headers=headers)).json()
    assert ad["status"] == "draft"
    assert 3 <= len(ad["screening_questions"]) <= 6


async def test_that_range_works_accepts_the_market_suggestion(flow: Flow) -> None:
    await seed_market(flow, "Barista", "Shiraz", 16)
    _, headers = await flow.business("usr_range")
    created = await flow.http.post("/v1/hires", json={"text": STORY}, headers=headers)
    assert created.status_code == 201, created.text
    hire_id = created.json()["hire_id"]
    hours = await flow.http.post(
        f"/v1/hires/{hire_id}/intake",
        json={"answer": "Saturday to Wednesday, 4 to 10 pm"},
        headers=headers,
    )
    assert hours.status_code == 200, hours.text
    asked = hours.json()
    assert asked["next_question"]["id"] == "salary"
    suggestion = asked["salary_suggestion"]
    assert suggestion["sufficient"] is True
    assert asked["next_question"]["text"].startswith(suggestion["text"])
    accepted = await flow.http.post(
        f"/v1/hires/{hire_id}/intake", json={"answer": "That range works"}, headers=headers
    )
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["next_question"]["id"] == "experience"
    hire = (await flow.http.get(f"/v1/hires/{hire_id}", headers=headers)).json()
    assert hire["salary"]["min"] == suggestion["min"]
    assert hire["salary"]["max"] == suggestion["max"]
    assert hire["salary"]["source"] == "niroo_ads"


async def test_agreeing_without_market_data_does_not_invent_a_range(flow: Flow) -> None:
    _, headers = await flow.business("usr_thin")
    story = "I need an experienced barista for the evening shift in Yazd, Kashani Street"
    created = await flow.http.post("/v1/hires", json={"text": story}, headers=headers)
    hire_id = created.json()["hire_id"]
    asked = (
        await flow.http.post(
            f"/v1/hires/{hire_id}/intake",
            json={"answer": "Saturday to Wednesday, 4 to 10 pm"},
            headers=headers,
        )
    ).json()
    assert asked["next_question"]["id"] == "salary"
    assert asked["salary_suggestion"]["sufficient"] is False
    vague = await flow.http.post(
        f"/v1/hires/{hire_id}/intake", json={"answer": "ok"}, headers=headers
    )
    assert vague.status_code == 200, vague.text
    assert vague.json()["next_question"]["id"] == "salary"
    named = await flow.http.post(
        f"/v1/hires/{hire_id}/intake",
        json={"answer": "15 to 18 million toman with insurance"},
        headers=headers,
    )
    assert named.json()["next_question"]["id"] == "experience"
    hire = (await flow.http.get(f"/v1/hires/{hire_id}", headers=headers)).json()
    assert hire["salary"]["min"] == 150_000_000
    assert hire["salary"]["max"] == 180_000_000


async def test_agent_cannot_approve_publishing(flow: Flow) -> None:
    biz, headers = await flow.business()
    body = await flow.intake(headers)
    response = await flow.decide(agent_headers("usr_owner", biz), body["pending_action_id"])
    assert response.status_code == 403
    problem = response.json()
    assert problem["code"] == "NIROO_REQUIRES_HUMAN"
    assert problem["type"] == "https://niroo.resana.ai/problems/requires-human"
    hire = (await flow.http.get(f"/v1/hires/{body['hire_id']}", headers=headers)).json()
    assert hire["state"] == "awaiting_publish_approval"
    assert hire["intake"]["pending_action_id"] == body["pending_action_id"]
    assert hire["intake"]["summary"]
    assert hire["intake"]["transcript"][-1]["author"] == "niroo"


async def test_publishing_needs_a_verified_phone(flow: Flow) -> None:
    _, headers = await flow.business("usr_unverified", phone_number_verified=False)
    body = await flow.intake(headers)
    response = await flow.decide(headers, body["pending_action_id"])
    assert response.status_code == 409
    assert response.json()["code"] == "NIROO_PHONE_NOT_VERIFIED"


async def test_publish_starts_collecting_and_emits_events(flow: Flow) -> None:
    biz, headers = await flow.business()
    hire_id, code = await flow.published(headers)
    hire = (await flow.http.get(f"/v1/hires/{hire_id}", headers=headers)).json()
    assert hire["state"] == "collecting"
    assert hire["collecting"] is True
    assert hire["expires_at"] is not None
    types = [e["type"] for e in await events(flow, biz)]
    assert "niroo.hire.started" in types
    assert "niroo.job.published" in types
    published = next(e for e in await events(flow, biz) if e["type"] == "niroo.job.published")
    assert published["data"]["hire_id"] == hire_id
    assert "+98" not in json.dumps(published["data"])
    job = await flow.http.get(f"/v1/public/jobs/{code}")
    assert job.status_code == 200, job.text
    page = job.json()
    assert "Barista" in page["title"]
    assert page["facts"]["employment_type"] == "full-time"
    assert page["open"] is True
    assert page["anti_fraud"]
    assert page["bale_url"].startswith("https://ble.ir/niroo_bot?start=")
    links = (await flow.http.get(f"/v1/hires/{hire_id}/links", headers=headers)).json()
    assert {link["kind"] for link in links} >= {"web", "bale_deeplink", "telegram_deeplink", "qr"}
    redirect = await flow.http.get(f"/v1/public/t/{code}")
    assert redirect.status_code == 307


async def test_full_hire_from_candidates_to_completion(flow: Flow) -> None:
    biz, headers = await flow.business()
    hire_id, code = await flow.published(headers)
    strong = [
        await flow.screen(code, name) for name in ("Sara Karimi", "Ali Mohammadi", "Mina Radan")
    ]
    weak = await flow.screen(code, "Reza Ahmadi", strong=False)

    agent = service_headers("niroo-agent", biz)
    built = await flow.http.post(f"/internal/v1/hires/{hire_id}/shortlist/build", headers=agent)
    assert built.status_code == 200, built.text
    shortlist = (await flow.http.get(f"/v1/hires/{hire_id}/shortlist", headers=headers)).json()
    assert shortlist["screened_count"] == 4
    names = [item["display_name"] for item in shortlist["items"]]
    assert "Sara K." in names
    assert "Reza A." not in names
    for item in shortlist["items"]:
        assert len(item["reasons"]) >= 2
        assert item["band"] in {"strong", "possible"}
    assert shortlist["rest_summary"] == "1 other: 1 isn't free on the shift days and hours."

    hire = (await flow.http.get(f"/v1/hires/{hire_id}", headers=headers)).json()
    assert hire["state"] == "shortlist_ready"

    top = shortlist["items"][0]
    second = shortlist["items"][1]
    for item in (top, second):
        chosen = await flow.http.post(
            f"/v1/shortlist-items/{item['shortlist_item_id']}/choice",
            json={"choice": "interview"},
            headers=headers,
        )
        assert chosen.status_code == 200, chosen.text

    availability = await flow.http.put(
        "/v1/settings/availability",
        json={"text": "Saturday and Sunday, 4 to 7 pm"},
        headers=headers,
    )
    assert availability.status_code == 200, availability.text
    assert len(availability.json()["weekly_slots"]) == 2

    proposed = await flow.http.post(
        f"/v1/hires/{hire_id}/interview-slots/propose",
        json={"kind": "in_person", "place": "Café Naranj, Zand Street"},
        headers=headers,
    )
    assert proposed.status_code in {200, 201}, proposed.text
    proposal = proposed.json()
    assert len(proposal["proposals"]) == 2
    for p in proposal["proposals"]:
        assert len(p["slots"]) == 3
    assert proposal["approval_id"] == proposal["pending_action_id"]
    waiting = (await flow.http.get("/v1/approvals", headers=headers)).json()
    assert proposal["pending_action_id"] in {card["id"] for card in waiting}

    approved = await flow.decide(headers, proposal["pending_action_id"])
    assert approved.status_code == 200, approved.text
    assert approved.json()["executed"] is True

    tokens = {cid: token for cid, token, _ in strong}
    top_token = tokens[top["candidate_id"]]
    second_token = tokens[second["candidate_id"]]
    interview = (await flow.http.get(f"/v1/public/candidates/{top_token}/interview")).json()
    assert interview["status"] == "proposed"
    picked = await flow.http.post(
        f"/v1/public/candidates/{top_token}/interview/pick", json={"slot_index": 0}
    )
    assert picked.status_code == 200, picked.text
    assert picked.json()["status"] == "scheduled"
    taken = await flow.http.post(
        f"/v1/public/candidates/{second_token}/interview/pick", json={"slot_index": 0}
    )
    if taken.status_code != 200:
        assert taken.json()["code"] == "NIROO_SLOT_UNAVAILABLE"
    ics = await flow.http.get(f"/v1/public/candidates/{top_token}/interview/ics")
    assert ics.status_code == 200
    assert "BEGIN:VCALENDAR" in ics.text

    listing = (await flow.http.get("/v1/interviews", headers=headers)).json()
    booked = next(i for i in listing if i["candidate_id"] == top["candidate_id"])
    outcome = await flow.http.post(
        f"/v1/interviews/{booked['id']}/outcome", json={"attended": True}, headers=headers
    )
    assert outcome.status_code == 200, outcome.text

    by_agent = await flow.http.post(
        f"/v1/candidates/{top['candidate_id']}/decisions",
        json={"type": "hire"},
        headers=agent_headers("usr_owner", biz),
    )
    assert by_agent.status_code == 403
    assert by_agent.json()["code"] == "NIROO_REQUIRES_HUMAN"
    assert by_agent.json()["draft_id"].startswith("pa_")

    hired = await flow.http.post(
        f"/v1/candidates/{top['candidate_id']}/decisions",
        json={"type": "hire", "start_date": "2026-11-01"},
        headers=headers,
    )
    assert hired.status_code in {200, 201}, hired.text
    assert hired.json()["candidate_status"] == "hired"
    assert hired.json()["next"] is not None

    preview = (
        await flow.http.get(f"/v1/hires/{hire_id}/rejections/preview", headers=headers)
    ).json()
    rejected_ids = {item["candidate_id"] for item in preview["items"]}
    assert weak[0] in rejected_ids
    assert top["candidate_id"] not in rejected_ids
    confirmed = await flow.http.post(
        f"/v1/hires/{hire_id}/rejections/confirm",
        json={"candidate_ids": sorted(rejected_ids)},
        headers=headers,
    )
    assert confirmed.status_code == 200, confirmed.text

    final = (await flow.http.get(f"/v1/hires/{hire_id}", headers=headers)).json()
    assert final["state"] == "completed"
    assert final["outcome"] == "hired"
    types = [e["type"] for e in await events(flow, biz)]
    assert "niroo.shortlist.ready" in types
    assert "niroo.hire.completed" in types
    assert "niroo.candidate.status_changed" in types

    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        rejects = (
            await session.scalars(
                select(OutboundMessage).where(
                    OutboundMessage.kind == "reject", OutboundMessage.candidate_id == weak[0]
                )
            )
        ).all()
    assert len(rejects) == 1
    assert "write “review”" in rejects[0].text
    status = (await flow.http.get(f"/v1/public/candidates/{weak[1]}")).json()
    assert status["status"] == "rejected"
    assert status["status_text"] == "You weren't selected this time"

    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        sent = (await session.scalars(select(OutboundMessage))).all()
        ledger = (await session.scalars(select(ActivityItem))).all()
        cards = (await session.scalars(select(PendingAction))).all()
    shortlist_card = next(m for m in sent if m.kind == "shortlist_ready")
    assert shortlist_card.text.startswith("Your shortlist for “Barista” is ready: ")
    invite = next(m for m in sent if m.kind == "invite")
    assert "1) " in invite.text
    assert "you'll get the exact address once you pick a time" in invite.text
    booked = next(m for m in sent if m.kind == "interview_scheduled")
    assert booked.buttons[0][0]["text"] == "I'll be there"
    for text in [m.text for m in sent] + [a.summary for a in ledger] + [c.summary for c in cards]:
        assert not PERSIAN.search(text), text


async def test_tenants_are_isolated(flow: Flow) -> None:
    _, first = await flow.business("usr_a", name="Café A")
    hire_id, _ = await flow.published(first)
    biz_b, second = await flow.business("usr_b", name="Café B")
    response = await flow.http.get(f"/v1/hires/{hire_id}", headers=second)
    assert response.status_code == 404
    listing = (await flow.http.get("/v1/hires", headers=second)).json()
    assert listing["items"] == []
    stolen = await flow.http.get(f"/v1/hires/{hire_id}", headers={**first, "X-Resana-Org": biz_b})
    assert stolen.status_code == 403
    async with tenant_session(flow.runtime.sessionmaker, biz_b) as session:
        assert (await session.scalars(select(HireProject))).all() == []
    async with tenant_session(flow.runtime.sessionmaker, SYSTEM_TENANT) as session:
        assert len((await session.scalars(select(HireProject))).all()) > 0


def first(items: list[dict[str, Any]], **match: Any) -> dict[str, Any]:
    return next(i for i in items if all(i.get(k) == v for k, v in match.items()))


async def test_a_longer_list_of_hires_asks_the_database_no_more_often(flow: Flow) -> None:
    biz, headers = await flow.business("usr_many_hires")
    seen: list[str] = []

    def note(_c: Any, _cur: Any, statement: str, *_: Any) -> None:
        seen.append(statement)

    async def listed() -> tuple[list[dict[str, Any]], int]:
        seen.clear()
        response = await flow.http.get("/v1/hires", params={"state": "all"}, headers=headers)
        assert response.status_code == 200, response.text
        return response.json()["items"], len(seen)

    hire_id, code = await flow.published(headers)
    await flow.screen(code, "Sara Karimi")
    # Start the trial before funding the other three concurrent projects.
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        for _ in range(3):
            session.add(
                ProjectCredit(id=new_id("crd"), tenant_id=biz, business_id=biz, kind="purchase")
            )
    sa_event.listen(Engine, "before_cursor_execute", note)
    try:
        one, short = await listed()
        for _ in range(3):
            more = await flow.http.post("/v1/hires", json={"text": STORY}, headers=headers)
            assert more.status_code == 201, more.text
        many, long = await listed()
    finally:
        sa_event.remove(Engine, "before_cursor_execute", note)
    assert len(one) == 1
    assert len(many) == 4
    assert short == long
    counted = next(h for h in many if h["id"] == hire_id)["counts"]
    assert counted == one[0]["counts"]
    assert counted["candidates"] == 1
