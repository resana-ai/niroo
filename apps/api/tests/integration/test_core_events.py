import asyncio
import json
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from sqlalchemy import func, select

from niroo_api import schemas
from niroo_api.db import SYSTEM_TENANT, tenant_session
from niroo_api.events import ANSWERS, calls_once, handler, relay_once
from niroo_api.models import (
    Business,
    BusinessMember,
    Candidate,
    ChannelLink,
    HireProject,
    OutboxEvent,
    Payment,
    PendingAction,
    ProjectCredit,
    ScreeningSession,
)
from niroo_api.services import billing
from niroo_api.services.context import Actor, Ctx
from niroo_common.events import CloudEvent
from niroo_common.ids import new_id

from ..conftest import Flow, service_headers

pytestmark = pytest.mark.integration
PLATFORM = "http://localhost:8090/platform/v1"


async def deliver(flow: Flow, event_type: str, data: dict[str, Any], tenant: str | None) -> str:
    event = CloudEvent(event_type, "resana-core", "subject", data, tenant_id=tenant)
    await handler(flow.runtime)(event)
    return event.id


async def row(flow: Flow, tenant: str, model: Any, key: str) -> Any:
    async with tenant_session(flow.runtime.sessionmaker, tenant) as session:
        return await session.get(model, key)


async def state(flow: Flow, headers: dict[str, str], hire_id: str) -> str:
    response = await flow.http.get(f"/v1/hires/{hire_id}", headers=headers)
    assert response.status_code == 200, response.text
    value: str = response.json()["state"]
    return value


async def test_linked_approval_uses_its_own_business_and_exact_decision(flow: Flow) -> None:
    biz, headers = await flow.business()
    org = "org_linked_approval"
    body = await flow.intake(headers)
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        linked = await session.get(Business, biz)
        card = await session.get(PendingAction, body["pending_action_id"])
        assert linked is not None
        assert card is not None
        linked.resana_org_id = org
        card.approval_request_id = "apr_linked_1"
    data = {
        "approval_id": "apr_linked_1",
        "org_id": org,
        "product": "niroo",
        "decision": "approved",
        "decided_by": "usr_owner",
        "refs": {"pending_action_id": body["pending_action_id"]},
    }
    for extra in (
        {"product": "fori"},
        {"decision": "expired"},
        {"decision": "not_a_decision"},
        {"org_id": "org_unrelated"},
        {"approval_id": "apr_unrelated", "payload": data["refs"]},
        {"approval_id": None},
        {"decided_by": "usr_unrelated"},
    ):
        await deliver(flow, "core.approval.decided", {**data, **extra}, org)
        assert await state(flow, headers, body["hire_id"]) == "awaiting_publish_approval"

    await deliver(flow, "core.approval.decided", data, org)
    assert await state(flow, headers, body["hire_id"]) == "collecting"
    await deliver(flow, "core.approval.decided", data, org)
    assert await state(flow, headers, body["hire_id"]) == "collecting"


async def test_an_unaddressed_decision_cannot_select_an_unlinked_card(flow: Flow) -> None:
    biz, headers = await flow.business()
    body = await flow.intake(headers)
    await deliver(
        flow, "core.approval.decided", {"decision": "approve", "decided_by": "usr_owner"}, biz
    )
    assert await state(flow, headers, body["hire_id"]) == "awaiting_publish_approval"


async def test_an_approval_decided_in_core_publishes_the_ad(flow: Flow) -> None:
    biz, headers = await flow.business()
    body = await flow.intake(headers)
    payload = {"payload": {"pending_action_id": body["pending_action_id"]}, "decision": "approve"}
    await deliver(flow, "core.approval.decided", payload, biz)
    assert await state(flow, headers, body["hire_id"]) == "awaiting_publish_approval"
    await deliver(flow, "core.approval.decided", {**payload, "decided_by": "usr_stranger"}, biz)
    assert await state(flow, headers, body["hire_id"]) == "awaiting_publish_approval"
    decided = {**payload, "decided_by": "usr_owner", "decided_by_name": "Reza Rezaei"}
    await deliver(flow, "core.approval.decided", decided, biz)
    assert await state(flow, headers, body["hire_id"]) == "collecting"
    await deliver(flow, "core.approval.decided", decided, biz)
    assert await state(flow, headers, body["hire_id"]) == "collecting"


async def test_a_rejection_in_core_returns_the_ad_to_draft(flow: Flow) -> None:
    biz, headers = await flow.business()
    body = await flow.intake(headers)
    data = {
        "payload": {"pending_action_id": body["pending_action_id"]},
        "decision": "reject",
        "decided_by": "usr_owner",
    }
    await deliver(flow, "core.approval.decided", data, biz)
    assert await state(flow, headers, body["hire_id"]) == "ad_draft"


async def test_core_job_ids_are_recorded_on_the_hire(flow: Flow) -> None:
    biz, headers = await flow.business()
    hire_id, _ = await flow.published(headers)
    await deliver(flow, "core.job.published", {"job_id": "rjob_missing"}, biz)
    await deliver(flow, "core.job.published", {"external_ref": "hire_unknown"}, biz)
    await deliver(
        flow,
        "core.job.published",
        {"external_ref": hire_id, "job_id": "rjob_1", "status": "pending_review"},
        biz,
    )
    hire = await row(flow, biz, HireProject, hire_id)
    assert hire.resana_job_id == "rjob_1"


async def requested_purchase(
    flow: Flow, biz: str, item: str, sid: str, hire_id: str | None = None
) -> dict[str, Any]:
    assert flow.siblings.router is not None
    route = flow.siblings.router.post(f"{PLATFORM}/checkout-sessions").mock(
        return_value=httpx.Response(201, json={"id": sid, "url": f"https://checkout.test/{sid}"})
    )
    amount = {"plus": 34_900_000, "project": 14_900_000, "extension": 7_450_000}[item]
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        company = await session.get(Business, biz)
        assert company is not None
        org = company.resana_org_id or biz
        ctx = Ctx(
            session=session,
            rt=flow.runtime,
            actor=Actor("user", company.owner_user_id, "Owner"),
            business=company,
        )
        checkout = await billing._resana_checkout(
            ctx, schemas.CheckoutIn.model_validate({"product": item, "hire_id": hire_id}), amount
        )
        assert checkout.session_id == sid
    body = json.loads(route.calls.last.request.content)
    assert (body["tenant"], body["product"], body["item"], body["amount"]) == (
        org,
        "niroo",
        item,
        {"amount": amount, "currency": "IRR"},
    )
    return {
        "org_id": org,
        "product": "niroo",
        "reason": "purchase",
        "amount_irr": amount,
        "item": item,
        "checkout_session_id": sid,
        "invoice_ref": "inv_" + sid,
    }


async def test_a_paid_entitlement_upgrades_the_plan_once(flow: Flow) -> None:
    biz, headers = await flow.business()
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        company = await session.get(Business, biz)
        assert company is not None
        company.resana_org_id = "org_payment"
    paid = await requested_purchase(flow, biz, "plus", "cs_1")
    for change in (
        {"status": "pending"},
        {"org_id": biz},
        {"product": "other"},
        {"amount_irr": 1},
        {"reason": "subscription"},
        {"amount_irr": "34900000"},
        {"item": "project"},
        {"invoice_ref": ""},
        {"checkout_session_id": "cs_uncaptured"},
    ):
        await deliver(flow, "core.entitlement.changed", {**paid, **change}, biz)
    assert (await row(flow, biz, Business, biz)).plus_until is None
    await asyncio.gather(*[deliver(flow, "core.entitlement.changed", paid, None) for _ in range(3)])
    company = await row(flow, biz, Business, biz)
    assert company.current_plan(datetime.now(UTC)) == "plus"
    end = company.plus_until
    assert timedelta(days=29) < end - datetime.now(UTC) <= timedelta(days=30)
    assert (await flow.http.get("/v1/business", headers=headers)).json()["plan"] == "plus"
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        credits = await session.scalar(
            select(func.count()).select_from(ProjectCredit).where(ProjectCredit.kind == "plus")
        )
        assert credits == 1
    paid2 = await requested_purchase(flow, biz, "plus", "cs_2")
    paid2["current_period_end"] = (end + timedelta(days=30)).isoformat()
    await deliver(flow, "core.entitlement.changed", paid2, "org_payment")
    await deliver(flow, "core.entitlement.changed", paid, "org_payment")
    company = await row(flow, biz, Business, biz)
    assert company.plus_until == end + timedelta(days=30)
    assert company.current_plan(company.plus_until) == "free"
    plan = (await flow.http.get("/v1/billing/plan", headers=headers)).json()
    assert plan["plan"] == "plus"
    assert plan["concurrent_limit"] == 3
    assert sorted(c["status"] for c in plan["credits"] if c["kind"] == "plus") == [
        "active",
        "superseded",
    ]


async def test_out_of_order_plus_replays_respect_the_paid_period(flow: Flow) -> None:
    biz, headers = await flow.business()
    first = await requested_purchase(flow, biz, "plus", "cs_older")
    second = await requested_purchase(flow, biz, "plus", "cs_newer")
    end = datetime.now(UTC) + timedelta(days=59)
    for bad in (None, 1, "not-a-date", "2040-12-01"):
        await deliver(flow, "core.entitlement.changed", {**first, "current_period_end": bad}, biz)
    assert (await row(flow, biz, Business, biz)).plus_until is None
    for receipt, period in ((second, end), (first, end - timedelta(days=30)), (second, end)):
        await deliver(
            flow,
            "core.entitlement.changed",
            {**receipt, "current_period_end": period.isoformat()},
            biz,
        )
    assert (await row(flow, biz, Business, biz)).plus_until == end
    plan = (await flow.http.get("/v1/billing/plan", headers=headers)).json()
    assert [c["status"] for c in plan["credits"] if c["kind"] == "plus"].count("active") == 1


async def test_plus_concurrent_reservations_and_expiry(flow: Flow) -> None:
    biz, headers = await flow.business()
    paid = await requested_purchase(flow, biz, "plus", "cs_plus")
    await deliver(flow, "core.entitlement.changed", paid, biz)
    results = await asyncio.gather(
        *[
            flow.http.post(
                "/v1/hires",
                json={"text": f"Experienced barista in Shiraz, evening shift {i}"},
                headers=headers,
            )
            for i in range(5)
        ]
    )
    assert sorted(r.status_code for r in results) == [201, 201, 201, 402, 402]
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        company = await session.get(Business, biz)
        plus = await session.scalar(select(ProjectCredit).where(ProjectCredit.kind == "plus"))
        assert company is not None
        assert plus is not None
        assert (
            await session.scalar(
                select(func.count())
                .select_from(HireProject)
                .where(HireProject.credit_id == plus.id)
            )
        ) == 3
        company.plus_until = plus.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    plan = (await flow.http.get("/v1/billing/plan", headers=headers)).json()
    assert plan["plan"] == "free"
    assert [c["status"] for c in plan["credits"] if c["kind"] == "plus"] == ["expired"]
    unused = await flow.http.post(
        "/v1/hires", json={"text": "Experienced barista in Shiraz"}, headers=headers
    )
    assert unused.status_code == 402
    assert plan["concurrent_limit"] == 3
    assert plan["usage"]["unused_trial"] == 1
    renewed = await requested_purchase(flow, biz, "plus", "cs_again")
    await deliver(flow, "core.entitlement.changed", renewed, biz)
    assert (await row(flow, biz, Business, biz)).plus_until > datetime.now(UTC) + timedelta(days=29)


async def test_extension_receipt_only_extends_its_original_active_hire(flow: Flow) -> None:
    biz, headers = await flow.business()
    hire_id, _ = await flow.published(headers)
    initial = (await row(flow, biz, HireProject, hire_id)).expires_at
    paid = await requested_purchase(flow, biz, "extension", "cs_ext", hire_id)
    await deliver(flow, "core.entitlement.changed", {**paid, "hire_id": "hire_other"}, biz)
    assert (await row(flow, biz, HireProject, hire_id)).expires_at == initial
    await asyncio.gather(*[deliver(flow, "core.entitlement.changed", paid, biz) for _ in range(2)])
    assert (await row(flow, biz, HireProject, hire_id)).expires_at == initial + timedelta(days=30)
    late = await requested_purchase(flow, biz, "extension", "cs_late", hire_id)
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        hire = await session.get(HireProject, hire_id)
        assert hire
        hire.state = "completed"
    await deliver(flow, "core.entitlement.changed", late, biz)
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        assert (
            await session.scalar(select(Payment.status).where(Payment.authority == "core:cs_late"))
            == "review"
        )
        assert (
            await session.scalar(
                select(ProjectCredit.id).where(ProjectCredit.checkout_session_id == "cs_late")
            )
            is None
        )
    result = await flow.http.post(
        "/v1/billing/checkout", json={"product": "extension", "hire_id": hire_id}, headers=headers
    )
    assert result.status_code == 409
    usage = (await flow.http.get("/v1/billing/plan", headers=headers)).json()["usage"]
    assert usage["payments_to_review"] == 1


async def test_one_off_credit_does_not_erase_plus_or_double_on_redelivery(flow: Flow) -> None:
    biz, _ = await flow.business()
    payment = await requested_purchase(flow, biz, "project", "cs_project")
    await deliver(flow, "core.entitlement.changed", payment, biz)
    await deliver(flow, "core.entitlement.changed", payment, biz)
    plus = await requested_purchase(flow, biz, "plus", "cs_subscription")
    await deliver(flow, "core.entitlement.changed", plus, biz)
    company = await row(flow, biz, Business, biz)
    assert company.current_plan(company.plus_until) == "project"
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        credits = (
            await session.scalars(select(ProjectCredit).where(ProjectCredit.kind == "purchase"))
        ).all()
        assert len(credits) == 1
        assert credits[0].status == "available"


async def test_unsubscribes_are_processed_once(flow: Flow) -> None:
    biz, headers = await flow.business()
    _, code = await flow.published(headers)
    candidate_id = (await flow.apply(code, "Sara Karimi"))["conversation"].split(":", 1)[1]
    event = CloudEvent(
        "core.contact.unsubscribed", "resana-core", "c", {"candidate_id": candidate_id}, biz
    )
    await handler(flow.runtime)(event)
    assert (await row(flow, biz, Candidate, candidate_id)).unsubscribed is True
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        candidate = await session.get(Candidate, candidate_id)
        assert candidate is not None
        candidate.unsubscribed = False
    await handler(flow.runtime)(event)
    assert (await row(flow, biz, Candidate, candidate_id)).unsubscribed is False


async def test_revoked_consent_stops_the_screening(flow: Flow) -> None:
    biz, headers = await flow.business()
    _, code = await flow.published(headers)
    candidate_id = (await flow.apply(code, "Ali Mohammadi"))["conversation"].split(":", 1)[1]
    consent = await flow.http.post(
        f"/internal/v1/candidates/{candidate_id}/consent",
        json={"granted": True},
        headers=service_headers("niroo-agent", biz),
    )
    assert consent.status_code == 200, consent.text
    granted = (await row(flow, biz, Candidate, candidate_id)).consent_ref
    await deliver(flow, "core.consent.revoked", {"grant_id": "cg_unknown"}, biz)
    assert (await row(flow, biz, Candidate, candidate_id)).unsubscribed is False
    await deliver(flow, "core.consent.revoked", {"grant_id": granted}, biz)
    candidate = await row(flow, biz, Candidate, candidate_id)
    assert candidate.unsubscribed is True
    assert candidate.consent_at is None
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        screening = await session.scalar(
            select(ScreeningSession).where(ScreeningSession.candidate_id == candidate_id)
        )
    assert screening is not None
    assert screening.state == "abandoned"


async def test_an_erasure_request_deletes_the_candidate_everywhere(flow: Flow) -> None:
    assert flow.siblings.router is not None
    reported = flow.siblings.router.post(f"{PLATFORM}/dsr/dsr_1/result").mock(
        return_value=httpx.Response(204)
    )
    exported = flow.siblings.router.post(f"{PLATFORM}/dsr/dsr_0/result").mock(
        return_value=httpx.Response(202, json={"accepted": True})
    )
    biz, headers = await flow.business()
    _, code = await flow.published(headers)
    applied = await flow.apply(code, "Mina Radan", phone="09121234567")
    candidate_id = applied["conversation"].split(":", 1)[1]
    subject = {"emails": [], "phones": ["+989121234567"]}
    access = {"subject": subject, "kind": "access", "dsr_id": "dsr_0"}
    await deliver(flow, "core.dsr.requested", access, None)
    assert await calls_once(flow.runtime)
    answer = json.loads(exported.calls[0].request.content)["summary"]
    assert answer["data"][0]["name"] == "Mina Radan"
    assert await row(flow, biz, Candidate, candidate_id) is not None
    erase = {"subject": subject, "kind": "delete", "dsr_id": "dsr_1"}
    await deliver(flow, "core.dsr.requested", erase, None)
    assert await calls_once(flow.runtime)
    assert await row(flow, biz, Candidate, candidate_id) is None
    assert reported.called
    sent = reported.calls[0].request.content
    assert b'"records":1' in sent.replace(b" ", b"")


async def test_an_answer_waits_until_core_takes_it(flow: Flow) -> None:
    assert flow.siblings.router is not None
    core = flow.siblings.router.post(f"{PLATFORM}/dsr/dsr_3/result")
    core.mock(return_value=httpx.Response(401))
    asked = {
        "subject": {"emails": [], "phones": ["+989121230000"]},
        "kind": "delete",
        "dsr_id": "dsr_3",
    }
    await deliver(flow, "core.dsr.requested", asked, None)
    assert not await calls_once(flow.runtime)
    await relay_once(flow.runtime)  # the bus relay leaves it alone

    core.mock(return_value=httpx.Response(204))
    before = core.call_count
    assert await calls_once(flow.runtime)
    assert await calls_once(flow.runtime)
    assert core.call_count == before + 1
    async with tenant_session(flow.runtime.sessionmaker, SYSTEM_TENANT) as session:
        stored = await session.scalar(select(OutboxEvent).where(OutboxEvent.topic == ANSWERS))
    assert stored is not None
    assert (stored.payload, stored.published_at is not None) == (b"", True)


async def test_a_deleted_user_loses_delegated_access(flow: Flow) -> None:
    biz, _ = await flow.business()
    delegate = new_id("mem")
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        session.add(
            BusinessMember(
                id=delegate,
                tenant_id=biz,
                business_id=biz,
                resana_user_id="usr_helper",
                display_name="Helper",
                role="delegate",
                agents_delegation_id="dlg_1",
            )
        )
    async with tenant_session(flow.runtime.sessionmaker, SYSTEM_TENANT) as session:
        session.add(
            ChannelLink(
                id=new_id("chl"),
                resana_user_id="usr_helper",
                platform="bale",
                chat_ref="555",
            )
        )
    await deliver(flow, "core.user.deleted", {"user_id": "usr_helper"}, None)
    member = await row(flow, biz, BusinessMember, delegate)
    assert member.status == "removed"
    assert member.agents_delegation_id is None
    async with tenant_session(flow.runtime.sessionmaker, SYSTEM_TENANT) as session:
        links = await session.scalar(
            select(func.count())
            .select_from(ChannelLink)
            .where(ChannelLink.resana_user_id == "usr_helper")
        )
    assert links == 0


async def test_the_cv_file_goes_too_even_when_storage_is_down(flow: Flow) -> None:
    assert flow.siblings.router is not None
    storage = flow.siblings.router.delete(url__regex=r"http://sourcing.test/internal/v1/files/.+")
    biz, headers = await flow.business()
    _, code = await flow.published(headers)
    candidate_id = (await flow.apply(code, "Reza Amini"))["conversation"].split(":", 1)[1]
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        candidate = await session.get(Candidate, candidate_id)
        assert candidate is not None
        candidate.cv_file_key = "biz/reza.pdf"
    storage.mock(return_value=httpx.Response(401))
    erased = await flow.http.delete(f"/v1/candidates/{candidate_id}", headers=headers)
    assert erased.status_code < 300, erased.text
    assert await row(flow, biz, Candidate, candidate_id) is None
    assert not await calls_once(flow.runtime)

    storage.mock(return_value=httpx.Response(204))
    before = storage.call_count
    assert await calls_once(flow.runtime)
    assert await calls_once(flow.runtime)
    assert storage.call_count == before + 1
    last = storage.calls.last.request
    assert last.url.path.endswith("/files/biz/reza.pdf")
    assert last.headers["x-niroo-business"] == biz


async def test_last_screening_is_reserved_and_expiry_does_not_overbook(flow: Flow) -> None:
    biz, headers = await flow.business()
    hire_id, _ = await flow.published(headers)
    service = service_headers("niroo-agent", biz)
    candidates = [
        Candidate(
            id=new_id("cand"),
            tenant_id=biz,
            hire_id=hire_id,
            ordinal=i,
            band="strong" if i < 20 else None,
            channel="web",
        )
        for i in range(1, 22)
    ]
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        session.add_all(candidates)
    paths = [f"/internal/v1/candidates/{candidate.id}/assessment" for candidate in candidates[-2:]]

    async def claim(index: int) -> bool:
        response = await flow.http.get(paths[index] + "-allowed", headers=service)
        assert response.status_code == 200
        return bool(response.json()["allowed"])

    answer = await asyncio.gather(claim(0), claim(1))
    assert sorted(answer) == [False, True]
    winner = answer.index(True)
    other = 1 - winner
    assert await claim(winner)
    assert not await claim(other)
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        held = await session.get(Candidate, candidates[19 + winner].id)
        assert held is not None
        held.assessment_reserved_until = datetime.now(UTC) - timedelta(minutes=1)
    assert await claim(other)
    data = {
        "criteria": [],
        "match_score": 0.5,
        "band": "strong",
        "model_version": "fixture",
        "prompt_version": "fixture",
    }
    late = await flow.http.post(paths[winner], headers=service, json=data)
    assert late.status_code == 402
    saved = await flow.http.post(paths[other], headers=service, json=data)
    assert saved.status_code == 201
    assert not await claim(winner)
    deleted = await flow.http.delete(f"/v1/candidates/{candidates[19 + other].id}", headers=headers)
    assert deleted.status_code == 204
    assert not await claim(winner)
    before = (await row(flow, biz, HireProject, hire_id)).expires_at
    extended = await requested_purchase(flow, biz, "extension", "cs_time", hire_id)
    await deliver(flow, "core.entitlement.changed", extended, biz)
    assert not await claim(winner)
    purchase = await requested_purchase(flow, biz, "project", "cs_more")
    await deliver(flow, "core.entitlement.changed", purchase, biz)
    assert await claim(winner)
    assert (await row(flow, biz, HireProject, hire_id)).expires_at == before + timedelta(days=60)


async def test_prepaid_projects_wait_for_plus_then_cover_distinct_hires(flow: Flow) -> None:
    biz, headers = await flow.business()
    for item, key in (("plus", "subscription"), ("project", "one"), ("project", "two")):
        receipt = await requested_purchase(flow, biz, item, key)
        await deliver(flow, "core.entitlement.changed", receipt, biz)
    url = "/v1/billing/plan"
    active = (await flow.http.get(url, headers=headers)).json()
    assert active["concurrent_limit"] == 3
    assert active["usage"]["unused_paid_credits"] == 2
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        company = await session.get(Business, biz)
        plus = await session.scalar(select(ProjectCredit).where(ProjectCredit.kind == "plus"))
        assert company is not None
        assert plus is not None
        company.plus_until = plus.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    after = (await flow.http.get(url, headers=headers)).json()
    assert after["concurrent_limit"] == 2
    assert after["plan"] == "project"
    results = await asyncio.gather(
        *[
            flow.http.post(
                "/v1/hires", json={"text": f"Barista in Shiraz shift {i}"}, headers=headers
            )
            for i in range(3)
        ]
    )
    assert sorted(r.status_code for r in results) == [201, 201, 402]
    after = (await flow.http.get(url, headers=headers)).json()
    assert after["active_projects"] == 2
    assert after["concurrent_limit"] == 2
    assert after["usage"]["unused_paid_credits"] == 0
    assert after["usage"]["unused_trial"] == 1
    assert [c["status"] for c in after["credits"] if c["kind"] == "purchase"] == [
        "reserved",
        "reserved",
    ]
