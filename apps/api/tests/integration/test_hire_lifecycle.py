from typing import Any

import pytest
from sqlalchemy import select

from niroo_api.db import SYSTEM_TENANT, tenant_session
from niroo_api.models import OutboxEvent

from ..conftest import Flow

pytestmark = pytest.mark.integration


async def versions(flow: Flow, headers: dict[str, str], hire_id: str) -> list[dict[str, Any]]:
    response = await flow.http.get(f"/v1/hires/{hire_id}/ad/versions", headers=headers)
    assert response.status_code == 200, response.text
    items: list[dict[str, Any]] = response.json()
    return sorted(items, key=lambda v: v["version"])


async def pending_publish(flow: Flow, headers: dict[str, str], hire_id: str) -> dict[str, Any]:
    cards = (await flow.http.get("/v1/approvals", headers=headers)).json()
    card: dict[str, Any] = next(
        c for c in cards if c["hire_id"] == hire_id and c["action"] == "publish"
    )
    return card


async def test_editing_needs_redrafts_the_ad_for_approval(flow: Flow) -> None:
    _, headers = await flow.business()
    hire_id, _ = await flow.published(headers)
    current = await flow.http.get(f"/v1/hires/{hire_id}", headers=headers)
    tag = current.headers["etag"]
    biased = await flow.http.patch(
        f"/v1/hires/{hire_id}",
        json={"must_have": ["Only men under 30"]},
        headers={**headers, "If-Match": tag},
    )
    assert biased.status_code == 422
    assert biased.json()["code"] == "NIROO_DISCRIMINATORY_REQUEST"
    edited = await flow.http.patch(
        f"/v1/hires/{hire_id}",
        json={
            "hours": "Saturday to Thursday, 5 to 11 pm",
            "salary_min": 170_000_000,
            "salary_max": 200_000_000,
            "salary_negotiable": True,
            "insurance": True,
            "experience_min_years": 3,
            "start": "Next week",
            "headcount": 2,
            "area": "Eram Street",
            "city": "Shiraz",
            "must_have": ["Latte art"],
            "nice_to_have": ["Speaks English"],
            "show_salary": False,
            "shortlist_size": 5,
            "shortlist_quorum": 10,
        },
        headers={**headers, "If-Match": tag},
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["headcount"] == 2
    stale = await flow.http.patch(
        f"/v1/hires/{hire_id}", json={"headcount": 3}, headers={**headers, "If-Match": tag}
    )
    assert stale.status_code == 412
    ads = await versions(flow, headers, hire_id)
    assert len(ads) == 2
    assert ads[-1]["change_note"] == "Needs edited"
    card = await pending_publish(flow, headers, hire_id)
    approved = await flow.decide(headers, card["id"])
    assert approved.status_code == 200, approved.text
    ad = (await flow.http.get(f"/v1/hires/{hire_id}/ad", headers=headers)).json()
    assert ad["version"] == 2
    assert "Eram Street" in str(ad["fact_sheet"])


async def test_the_owner_rewrites_edits_and_approves_the_ad(flow: Flow) -> None:
    _, headers = await flow.business()
    body = await flow.intake(headers)
    hire_id = body["hire_id"]
    unclear = await flow.http.post(
        f"/v1/hires/{hire_id}/ad/regenerate",
        json={"instruction": "zzz qqq"},
        headers=headers,
    )
    assert unclear.status_code == 422
    shorter = await flow.http.post(
        f"/v1/hires/{hire_id}/ad/regenerate",
        json={"instruction": "make it shorter and more formal"},
        headers=headers,
    )
    assert shorter.status_code == 200, shorter.text
    assert shorter.json()["options"]["short"] is True
    current = await flow.http.get(f"/v1/hires/{hire_id}/ad", headers=headers)
    variants = current.json()["variants"]
    variants["channel"]["body"] = variants["channel"]["body"] + "\nWe close on Fridays."
    put = await flow.http.put(
        f"/v1/hires/{hire_id}/ad",
        json={"variants": variants, "change_note": "Added closing day"},
        headers={**headers, "If-Match": current.headers["etag"]},
    )
    assert put.status_code == 200, put.text
    scam = dict(variants)
    scam["channel"] = {**variants["channel"], "body": "Pay a 2 million toman registration fee"}
    refused = await flow.http.put(
        f"/v1/hires/{hire_id}/ad",
        json={"variants": scam},
        headers={**headers, "If-Match": put.headers["etag"]},
    )
    assert refused.status_code == 422
    approved = await flow.http.post(f"/v1/hires/{hire_id}/ad/approve", headers=headers)
    assert approved.status_code == 200, approved.text
    hire = (await flow.http.get(f"/v1/hires/{hire_id}", headers=headers)).json()
    assert hire["state"] == "collecting"
    notes = [v["change_note"] for v in await versions(flow, headers, hire_id)]
    assert "Added closing day" in notes


async def test_screening_questions_can_be_replaced(flow: Flow) -> None:
    _, headers = await flow.business()
    hire_id, _ = await flow.published(headers)
    current = (
        await flow.http.get(f"/v1/hires/{hire_id}/screening-questions", headers=headers)
    ).json()
    items = current["items"][:3]
    items.append(
        {
            "key": "latte",
            "order": 3,
            "text": "Can you pour latte art?",
            "type": "yes_no",
            "criterion": "skill",
        }
    )
    replaced = await flow.http.put(
        f"/v1/hires/{hire_id}/screening-questions", json={"items": items}, headers=headers
    )
    assert replaced.status_code == 200, replaced.text
    assert replaced.json()["needs_approval"] is True
    assert [q["key"] for q in replaced.json()["items"]][-1] == "latte"
    biased = [
        *items[:3],
        {"key": "age", "text": "How old are you?", "type": "number", "criterion": "age"},
    ]
    refused = await flow.http.put(
        f"/v1/hires/{hire_id}/screening-questions", json={"items": biased}, headers=headers
    )
    assert refused.status_code == 422


async def test_channels_are_added_posted_and_removed(flow: Flow) -> None:
    _, headers = await flow.business()
    hire_id, _ = await flow.published(headers)
    locked = await flow.http.post(
        f"/v1/hires/{hire_id}/publications", json={"channel": "divar"}, headers=headers
    )
    assert locked.status_code == 402
    added = await flow.http.post(
        f"/v1/hires/{hire_id}/publications", json={"channel": "own_telegram"}, headers=headers
    )
    assert added.status_code == 201, added.text
    assert (await flow.decide(headers, added.json()["id"])).status_code == 200
    publications = (
        await flow.http.get(f"/v1/hires/{hire_id}/publications", headers=headers)
    ).json()
    target = next(p for p in publications if p["channel"] == "own_telegram")
    posted = await flow.http.post(
        f"/v1/publications/{target['id']}/mark-posted",
        json={"url": "https://t.me/narenj_jobs/12"},
        headers=headers,
    )
    assert posted.status_code == 200, posted.text
    assert posted.json()["status"] == "published"
    assert posted.json()["url"] == "https://t.me/narenj_jobs/12"
    removed = await flow.http.delete(f"/v1/publications/{target['id']}", headers=headers)
    assert removed.status_code == 204
    missing = await flow.http.delete("/v1/publications/pub_missing", headers=headers)
    assert missing.status_code == 404
    async with tenant_session(flow.runtime.sessionmaker, SYSTEM_TENANT) as session:
        topics = list(await session.scalars(select(OutboxEvent.topic)))
    assert "niroo-int.publication" in topics


async def test_extending_and_duplicating_need_a_payment(flow: Flow) -> None:
    _, headers = await flow.business()
    hire_id, _ = await flow.published(headers)
    before = (await flow.http.get(f"/v1/hires/{hire_id}", headers=headers)).json()
    extend = await flow.http.post(f"/v1/hires/{hire_id}/extend", headers=headers)
    assert extend.status_code == 402
    assert extend.json()["product"] == "extension"
    await flow.pay(headers, "extension", hire_id)
    after = (await flow.http.get(f"/v1/hires/{hire_id}", headers=headers)).json()
    assert after["expires_at"] > before["expires_at"]

    duplicate = await flow.http.post(f"/v1/hires/{hire_id}/duplicate", headers=headers)
    assert duplicate.status_code == 402
    await flow.pay(headers)
    upgraded = (await flow.http.get("/v1/billing/plan", headers=headers)).json()
    assert {c["kind"]: c["status"] for c in upgraded["credits"]}["purchase"] == "consumed"
    still = await flow.http.post(f"/v1/hires/{hire_id}/duplicate", headers=headers)
    assert still.status_code == 402
    await flow.pay(headers)
    copy = await flow.http.post(f"/v1/hires/{hire_id}/duplicate", headers=headers)
    assert copy.status_code == 201, copy.text
    clone = copy.json()
    assert clone["role_title"] == before["role_title"]
    assert clone["state"] == "awaiting_publish_approval"
    assert clone["id"] != hire_id


async def test_collection_can_stop_and_the_salary_can_be_resuggested(flow: Flow) -> None:
    _, headers = await flow.business()
    hire_id, _ = await flow.published(headers)
    suggestion = await flow.http.post(f"/v1/hires/{hire_id}/salary-suggestion", headers=headers)
    assert suggestion.status_code == 200, suggestion.text
    assert "sample_size" in suggestion.json()
    stopped = await flow.http.post(f"/v1/hires/{hire_id}/stop-collecting", headers=headers)
    assert stopped.status_code == 200, stopped.text
    assert stopped.json()["collecting"] is False
    unreviewed = await flow.http.post(f"/v1/hires/{hire_id}/export-to-kadr", headers=headers)
    assert unreviewed.status_code == 422
    kadr = await flow.http.get(f"/v1/hires/{hire_id}/export-to-kadr", headers=headers)
    assert kadr.status_code == 409
    assert kadr.json()["code"] == "NIROO_KADR_NOT_CONNECTED"
    assert kadr.json()["title"] == "Kadr is not connected"
    unknown = await flow.http.get("/v1/hires/hire_missing/export-to-kadr", headers=headers)
    assert unknown.status_code == 404
