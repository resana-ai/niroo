import hashlib
import time
from types import SimpleNamespace

import pytest

from niroo_api.api.deps import PUBLIC_LIMIT, WRITE_LIMIT
from niroo_api.services.captcha import leading_zero_bits
from niroo_common import kv

from ..conftest import KEYS, PERSIAN, Flow, agent_headers, owner_headers

pytestmark = pytest.mark.integration


async def test_problems_are_rfc9457(flow: Flow) -> None:
    response = await flow.http.get("/v1/hires")
    assert response.status_code == 401
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert body["type"] == "https://niroo.resana.ai/problems/unauthenticated"
    assert body["code"] == "NIROO_UNAUTHENTICATED"
    assert body["status"] == 401
    missing_scope = await flow.http.get(
        "/v1/me", headers={"Authorization": f"Bearer {KEYS.token('usr_x', scope='openid')}"}
    )
    assert missing_scope.status_code in {200, 403}


async def test_nul_characters_are_refused_before_they_reach_postgres(flow: Flow) -> None:
    _, headers = await flow.business("usr_nul")
    for params in ({"hire_id": "\x00"}, {"status": "a\x00b"}):
        listed = await flow.http.get("/v1/interviews", params=params, headers=headers)
        assert listed.status_code == 422, listed.text
        assert listed.json()["code"] == "NIROO_VALIDATION_ERROR"
        assert listed.json()["detail"] == "Text can't contain NUL characters."
    path = await flow.http.get("/v1/hires/hire%00x", headers=headers)
    assert path.status_code == 422
    created = await flow.http.post(
        "/v1/hires", json={"text": "I need a bar\u0000ista in Shiraz"}, headers=headers
    )
    assert created.status_code == 422, created.text
    assert "NUL characters" in created.text
    fine = await flow.http.get("/v1/interviews", params={"hire_id": "hire_x"}, headers=headers)
    assert fine.status_code == 200


async def test_discriminatory_need_is_refused_with_an_alternative(flow: Flow) -> None:
    _, headers = await flow.business("usr_bias")
    response = await flow.http.post(
        "/v1/hires",
        json={
            "text": "I need a sales assistant for a clothes shop, women only, under 25 years old"
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text
    body = response.json()
    attributes = {r["attribute"] for r in body["refused"]}
    assert {"gender", "age"} <= attributes
    assert all(r["alternative"] for r in body["refused"])
    assert "I won't put “women only” and a few similar conditions" in body["reply"]
    assert "My suggestion: “" in body["reply"]


async def test_persian_discriminatory_need_is_refused_in_english(flow: Flow) -> None:
    _, headers = await flow.business("usr_bias_fa")
    response = await flow.http.post(
        "/v1/hires",
        json={"text": "یه فروشنده خانم زیر ۲۵ سال برای مغازه‌ی لباس می‌خوام"},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    body = response.json()
    attributes = {r["attribute"] for r in body["refused"]}
    assert {"gender", "age"} <= attributes
    explanation = body["reply"][body["reply"].index("I won't put") :]
    assert not PERSIAN.search(explanation.replace(body["refused"][0]["span"], ""))
    assert "My suggestion: “" in explanation


async def test_ad_edits_are_checked_for_bias_and_fraud(flow: Flow) -> None:
    _, headers = await flow.business("usr_edit")
    body = await flow.intake(headers)
    hire_id = body["hire_id"]
    current = await flow.http.get(f"/v1/hires/{hire_id}/ad", headers=headers)
    etag = current.headers["ETag"]
    malformed = await flow.http.put(
        f"/v1/hires/{hire_id}/ad",
        json={"fact_sheet": {"extra": ["x"]}},
        headers={**headers, "If-Match": etag},
    )
    assert malformed.status_code == 422

    no_precondition = await flow.http.put(
        f"/v1/hires/{hire_id}/ad", json={"change_note": "x"}, headers=headers
    )
    assert no_precondition.status_code == 428

    stale = await flow.http.put(
        f"/v1/hires/{hire_id}/ad",
        json={"change_note": "x"},
        headers={**headers, "If-Match": '"99"'},
    )
    assert stale.status_code == 412
    assert stale.json()["code"] == "NIROO_VERSION_CONFLICT"

    biased = await flow.http.put(
        f"/v1/hires/{hire_id}/ad",
        json={"variants": {"resana": {"title": "Barista (men only)", "body": "Single men only"}}},
        headers={**headers, "If-Match": etag},
    )
    assert biased.status_code == 422
    assert biased.json()["code"] == "NIROO_DISCRIMINATORY_REQUEST"
    assert biased.json()["detail"].startswith("I won't put “men only”")

    fraud = await flow.http.put(
        f"/v1/hires/{hire_id}/ad",
        json={
            "variants": {
                "resana": {
                    "title": "Barista",
                    "body": "To register, pay 200 thousand toman to this card and send us the SMS code",
                }
            }
        },
        headers={**headers, "If-Match": etag},
    )
    assert fraud.status_code == 422
    assert fraud.json()["code"] == "NIROO_PROHIBITED_CONTENT"
    assert fraud.json()["detail"] == (
        "The ad must not ask candidates for money, SMS codes or ID documents."
    )

    ok = await flow.http.put(
        f"/v1/hires/{hire_id}/ad",
        json={
            "fact_sheet": {"extra": [{"question": "Do you have parking?", "answer": "Yes"}]},
            "change_note": "Parking",
        },
        headers={**headers, "If-Match": etag},
    )
    assert ok.status_code == 200, ok.text
    assert ok.headers["ETag"] != etag
    cards = (await flow.http.get("/v1/approvals", headers=headers)).json()
    publish_cards = [c for c in cards if c["action"] == "publish" and c["hire_id"] == hire_id]
    assert len(publish_cards) == 1
    assert publish_cards[0]["id"] != body["pending_action_id"]
    stale_card = await flow.decide(headers, body["pending_action_id"])
    assert stale_card.status_code == 409


async def test_prohibited_content_reaches_ops_queue(flow: Flow) -> None:
    _, headers = await flow.business("usr_fraud")
    body = await flow.intake(headers)
    etag = (await flow.http.get(f"/v1/hires/{body['hire_id']}/ad", headers=headers)).headers["ETag"]
    blocked = await flow.http.put(
        f"/v1/hires/{body['hire_id']}/ad",
        json={
            "variants": {
                "resana": {
                    "title": "Barista",
                    "body": "A copy of your national ID card and a deposit are required",
                }
            }
        },
        headers={**headers, "If-Match": etag},
    )
    assert blocked.status_code == 422
    ops = owner_headers("usr_ops", scope="niroo.ops")
    reports = await flow.http.get("/v1/ops/abuse-reports", headers=ops)
    assert reports.status_code == 200, reports.text
    assert any(r["hire_id"] == body["hire_id"] for r in reports.json())
    forbidden = await flow.http.get("/v1/ops/abuse-reports", headers=headers)
    assert forbidden.status_code == 403


async def test_second_project_needs_a_credit_until_payment_lands(flow: Flow) -> None:
    biz, headers = await flow.business("usr_credit")
    await flow.intake(headers)
    second = await flow.http.post("/v1/hires", json={"text": "I need a cashier"}, headers=headers)
    assert second.status_code == 402
    assert second.json()["code"] == "NIROO_PROJECT_CREDIT_REQUIRED"
    assert second.json()["detail"] == "Buy a project credit to start a new project."
    checkout = await flow.http.post(
        "/v1/billing/checkout", json={"product": "project"}, headers=headers
    )
    assert checkout.status_code == 201, checkout.text
    session_id = checkout.json()["session_id"]
    pay_url = checkout.json()["checkout_url"]
    assert pay_url.startswith("https://sandbox.zarinpal.com/pg/StartPay/A")
    authority = pay_url.rsplit("/", 1)[1]
    sent = flow.siblings.outside.payments[authority]
    assert sent["callback_url"] == (
        f"http://niroo.test/api/v1/public/payments/zarinpal?payment={session_id}"
    )
    assert sent["currency"] == "IRR"
    back = await flow.http.get(
        "/v1/public/payments/zarinpal",
        params={"payment": session_id, "Authority": authority, "Status": "OK"},
    )
    assert back.status_code == 303
    assert back.headers["location"] == ("http://niroo.test/settings/billing?paid=1")
    again = await flow.http.get(
        "/v1/public/payments/zarinpal",
        params={"payment": session_id, "Authority": authority, "Status": "OK"},
    )
    assert "paid=1" in again.headers["location"]
    plan = (await flow.http.get("/v1/billing/plan", headers=headers)).json()
    assert sum(1 for c in plan["credits"] if c["kind"] == "purchase") == 1
    third = await flow.http.post("/v1/hires", json={"text": "I need a cashier"}, headers=headers)
    assert third.status_code == 201, third.text
    fourth = await flow.http.post(
        "/v1/hires", json={"text": "I need a stock keeper"}, headers=headers
    )
    assert fourth.status_code == 402
    activity = (await flow.http.get("/v1/activity", headers=headers)).json()
    summaries = {a["summary"] for a in activity["items"] if a["kind"] == "payment"}
    assert "Payment received: Hiring project" in summaries
    assert biz


async def test_canceled_or_forged_payments_grant_nothing(flow: Flow) -> None:
    _, headers = await flow.business("usr_cancelpay")
    checkout = (
        await flow.http.post("/v1/billing/checkout", json={"product": "plus"}, headers=headers)
    ).json()
    authority = checkout["checkout_url"].rsplit("/", 1)[1]
    forged = await flow.http.get(
        "/v1/public/payments/zarinpal",
        params={"payment": checkout["session_id"], "Authority": "A" + "0" * 35, "Status": "OK"},
    )
    assert forged.status_code == 404
    canceled = await flow.http.get(
        "/v1/public/payments/zarinpal",
        params={"payment": checkout["session_id"], "Authority": authority, "Status": "NOK"},
    )
    assert "paid=0" in canceled.headers["location"]
    late = await flow.http.get(
        "/v1/public/payments/zarinpal",
        params={"payment": checkout["session_id"], "Authority": authority, "Status": "OK"},
    )
    assert "paid=0" in late.headers["location"]
    plan = (await flow.http.get("/v1/billing/plan", headers=headers)).json()
    assert plan["plan"] == "free"


async def test_idempotency_key_replays_and_rejects_reuse(flow: Flow) -> None:
    _, headers = await flow.business("usr_idem")
    keyed = {**headers, "Idempotency-Key": "k-hire-1"}
    first = await flow.http.post("/v1/hires", json={"text": "I need a barista"}, headers=keyed)
    again = await flow.http.post("/v1/hires", json={"text": "I need a barista"}, headers=keyed)
    assert first.status_code == again.status_code == 201
    assert first.json()["hire_id"] == again.json()["hire_id"]
    assert again.headers.get("Idempotent-Replayed") == "true"
    reused = await flow.http.post("/v1/hires", json={"text": "I need a cook"}, headers=keyed)
    assert reused.status_code == 422
    assert reused.json()["code"] == "NIROO_IDEMPOTENCY_KEY_REUSED"


async def test_business_patch_uses_etags(flow: Flow) -> None:
    _, headers = await flow.business("usr_etag")
    current = await flow.http.get("/v1/business", headers=headers)
    etag = current.headers["ETag"]
    updated = await flow.http.patch(
        "/v1/business", json={"area": "Eram Street"}, headers={**headers, "If-Match": etag}
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["area"] == "Eram Street"
    lost = await flow.http.patch(
        "/v1/business", json={"area": "Maaliabad"}, headers={**headers, "If-Match": etag}
    )
    assert lost.status_code == 412


async def test_agents_cannot_change_autonomy(flow: Flow) -> None:
    biz, headers = await flow.business("usr_auto")
    body = {"profile": "autonomous_within_limits", "auto_actions": ["message_ack", "invite"]}
    by_agent = await flow.http.put(
        "/v1/settings/autonomy", json=body, headers=agent_headers("usr_auto", biz)
    )
    assert by_agent.status_code == 403
    by_owner = await flow.http.put("/v1/settings/autonomy", json=body, headers=headers)
    assert by_owner.status_code == 200, by_owner.text
    assert by_owner.json()["daily_caps"] == {"auto_messages": 50, "invites": 20}


async def test_pause_resume_and_cancel(flow: Flow) -> None:
    _, headers = await flow.business("usr_pause")
    hire_id, code = await flow.published(headers)
    paused = await flow.http.post(f"/v1/hires/{hire_id}/pause", headers=headers)
    assert paused.json()["state"] == "paused"
    job = (await flow.http.get(f"/v1/public/jobs/{code}")).json()
    assert job["open"] is False
    resumed = await flow.http.post(f"/v1/hires/{hire_id}/resume", headers=headers)
    assert resumed.json()["state"] == "collecting"
    cancelled = await flow.http.post(f"/v1/hires/{hire_id}/cancel", headers=headers)
    assert cancelled.json()["state"] == "cancelled"
    again = await flow.http.post(f"/v1/hires/{hire_id}/pause", headers=headers)
    assert again.status_code == 409


def _failing(challenge: str, difficulty: int) -> str:
    nonce = 0
    while leading_zero_bits(hashlib.sha256(f"{challenge}:{nonce}".encode()).digest()) >= difficulty:
        nonce += 1
    return str(nonce)


def fixed_window(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Only advance the KV bucket clock, leaving HTTP and token expiry on real time."""
    now = [1_800_000_000.0]
    monkeypatch.setattr(kv, "time", SimpleNamespace(time=lambda: now[0], monotonic=time.monotonic))
    return now


async def test_public_endpoints_are_rate_limited(
    flow: Flow, monkeypatch: pytest.MonkeyPatch
) -> None:
    fixed_window(monkeypatch)
    _, headers = await flow.business("usr_rate")
    _, code = await flow.published(headers)
    statuses = []
    for i in range(PUBLIC_LIMIT + 2):
        issued = (await flow.http.get("/v1/public/captcha")).json()
        challenge = issued["challenge"]
        response = await flow.http.post(
            f"/v1/public/apply/{code}",
            json={
                "name": f"Candidate {i}",
                "captcha": {
                    "challenge": challenge,
                    "nonce": _failing(challenge, issued["difficulty"]),
                },
            },
        )
        statuses.append(response.status_code)
        if response.status_code == 429:
            assert "RateLimit-Reset" in response.headers or "Retry-After" in response.headers
    assert 429 in statuses
    assert statuses[0] == 422


async def test_project_report_is_an_english_ltr_document(flow: Flow) -> None:
    _, headers = await flow.business("usr_report_pdf", name="Café <Naranj>")
    hire_id, _ = await flow.published(headers)
    created = await flow.http.post(
        "/v1/exports", json={"kind": "project_pdf", "hire_id": hire_id}, headers=headers
    )
    assert created.status_code == 201, created.text
    assert created.json()["status"] == "ready"
    html = flow.siblings.rendered[-1]
    assert "<html dir='ltr' lang='en'>" in html
    assert "<h1>Project report: Barista</h1>" in html
    assert "<p>Café &lt;Naranj&gt;</p>" in html
    assert "<th>Channel</th><th>Views</th><th>Started</th><th>Finished</th>" in html
    assert "<td>Resana</td>" in html
    assert not PERSIAN.search(html)


async def test_reading_your_own_profile_is_not_held_to_the_write_limit(
    flow: Flow, monkeypatch: pytest.MonkeyPatch
) -> None:
    await flow.business("usr_reads_me")
    now = fixed_window(monkeypatch)
    headers = owner_headers("usr_reads_me")
    statuses = {(await flow.http.get("/v1/me", headers=headers)).status_code for _ in range(70)}
    assert statuses == {200}
    tokens = [
        (await flow.http.post("/v1/me/link-tokens", headers=headers)).status_code
        for _ in range(WRITE_LIMIT + 1)
    ]
    assert tokens == [201] * WRITE_LIMIT + [429]
    now[0] += 60
    assert (await flow.http.post("/v1/me/link-tokens", headers=headers)).status_code == 201
