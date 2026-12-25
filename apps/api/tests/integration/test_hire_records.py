"""A hire reaches Pazira only when the hired person says yes, through Core's hire record."""

import asyncio
import json

import httpx
import pytest

from niroo_api.db import tenant_session
from niroo_api.models import Candidate

from ..conftest import Flow, service_headers
from .test_companion_boards import CORE, Companion, paid_business, stack
from .test_talent_pool import outbound

__all__ = ["stack"]
pytestmark = pytest.mark.integration


async def hired_person(stack: Flow, sub: str) -> tuple[str, str]:
    biz, headers = await paid_business(stack, sub)
    _, code = await stack.published(headers)
    candidate_id, _, _ = await stack.screen(code, "Sara Ahmadi")
    async with tenant_session(stack.runtime.sessionmaker, biz) as session:
        candidate = await session.get(Candidate, candidate_id)
        assert candidate is not None
        candidate.phone_e164 = "+989120000001"
        candidate.status = "interviewed"
    hired = await stack.http.post(
        f"/v1/candidates/{candidate_id}/decisions", json={"type": "hire"}, headers=headers
    )
    assert hired.status_code in {200, 201}, hired.text
    return biz, candidate_id


async def test_the_hired_person_is_asked_and_yes_records_the_hire(stack: Flow) -> None:
    router = stack.siblings.router
    assert router is not None
    grants = router.post(f"{CORE}/grants").mock(
        return_value=httpx.Response(
            201, json={"id": "cg_1", "grant_id": "cg_1", "status": "active"}
        )
    )
    records = router.put(url__regex=rf"^{CORE}/hires/.+$").mock(
        return_value=httpx.Response(200, json={})
    )
    Companion().install(router)
    biz, candidate_id = await hired_person(stack, "usr_onboard_yes")
    [message] = await outbound(stack, biz, "hired")
    assert message.buttons[0][0]["data"] == f"onboard:yes:{candidate_id}"
    assert not records.called

    responses = await asyncio.gather(
        *(
            stack.http.post(
                f"/internal/v1/candidates/{candidate_id}/onboarding",
                headers=service_headers("niroo-chat", biz),
            )
            for _ in range(2)
        )
    )
    assert [r.status_code for r in responses] == [200, 200]
    assert records.call_count == 1
    assert grants.calls.last.request.headers["Idempotency-Key"].startswith("niroo-onboard-")
    grant = json.loads(grants.calls.last.request.content)
    assert grant["subject"] == f"hire:niroo:{candidate_id}"
    assert grant["purpose"] == "pazira.onboarding"
    record = json.loads(records.calls.last.request.content)
    assert record["name"] == "Sara Ahmadi"
    assert record["consent_grant_id"] == "cg_1"
    assert record["mobile"].startswith("+98")


async def test_without_a_consent_id_nothing_is_recorded(stack: Flow) -> None:
    router = stack.siblings.router
    assert router is not None
    router.post(f"{CORE}/grants").mock(return_value=httpx.Response(201, json={"status": "active"}))
    records = router.put(url__regex=rf"^{CORE}/hires/.+$").mock(
        return_value=httpx.Response(200, json={})
    )
    Companion().install(router)
    biz, candidate_id = await hired_person(stack, "usr_onboard_no_id")
    shared = await stack.http.post(
        f"/internal/v1/candidates/{candidate_id}/onboarding",
        headers=service_headers("niroo-chat", biz),
    )
    assert shared.status_code == 503, shared.text
    assert not records.called


async def test_retries_use_the_same_grant_and_only_record_a_success_once(stack: Flow) -> None:
    router = stack.siblings.router
    assert router is not None
    grants = router.post(f"{CORE}/grants").mock(return_value=httpx.Response(201, json={"id": "g1"}))
    records = router.put(url__regex=rf"^{CORE}/hires/.+$").mock(
        side_effect=[httpx.Response(500), httpx.Response(200, json={})]
    )
    Companion().install(router)
    biz, candidate_id = await hired_person(stack, "usr_onboard_retry")
    grants.calls.clear()
    for expected in (503, 200, 200):
        response = await stack.http.post(
            f"/internal/v1/candidates/{candidate_id}/onboarding",
            headers=service_headers("niroo-chat", biz),
        )
        assert response.status_code == expected, response.text
    assert records.call_count == 2
    assert grants.call_count == 2
    assert len({call.request.headers["Idempotency-Key"] for call in grants.calls}) == 1


async def test_nobody_who_was_not_hired_can_be_shared(stack: Flow) -> None:
    assert stack.siblings.router is not None
    Companion().install(stack.siblings.router)
    biz, headers = await paid_business(stack, "usr_onboard_no")
    _, code = await stack.published(headers)
    candidate_id, _, _ = await stack.screen(code, "Kian Ahmadi")
    refused = await stack.http.post(
        f"/internal/v1/candidates/{candidate_id}/onboarding",
        headers=service_headers("niroo-chat", biz),
    )
    assert refused.status_code == 409
