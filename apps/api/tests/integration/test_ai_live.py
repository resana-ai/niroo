from typing import Any

import pytest

from niroo_api.db import SYSTEM_TENANT, tenant_session
from niroo_api.models import HireProject
from niroo_testkit import free_model, openrouter_key

from ..conftest import Flow

pytestmark = [
    pytest.mark.integration,
    pytest.mark.llm,
    pytest.mark.skipif(openrouter_key() is None, reason="OPENROUTER_API_KEY is not set"),
]


async def needs_of(flow: Flow, hire_id: str) -> dict[str, Any]:
    async with tenant_session(flow.runtime.sessionmaker, SYSTEM_TENANT) as session:
        hire = await session.get(HireProject, hire_id)
        assert hire is not None
        return dict(hire.needs)


async def test_english_need_is_understood_by_a_free_model(flow: Flow) -> None:
    flow.runtime.ai = free_model()
    _, headers = await flow.business("usr_ai_english")
    response = await flow.http.post(
        "/v1/hires",
        json={
            "text": "We need two cashiers for the morning shift, 12 to 14 million toman a month, "
            "no experience needed"
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text
    needs = await needs_of(flow, response.json()["hire_id"])
    assert needs["role_title"]
    assert needs["headcount"] == 2
    assert needs["salary"]["min_rial"] == 120_000_000
    assert needs["salary"]["max_rial"] == 140_000_000
    assert needs["experience_min_years"] == 0


async def test_free_model_turns_a_free_form_answer_into_hours(flow: Flow) -> None:
    flow.runtime.ai = free_model()
    _, headers = await flow.business("usr_ai_hours")
    created = await flow.http.post(
        "/v1/hires", json={"text": "I need a barista for my café in Shiraz"}, headers=headers
    )
    hire_id = created.json()["hire_id"]
    answered = await flow.http.post(
        f"/v1/hires/{hire_id}/intake",
        json={"answer": "from noon until eight in the evening, every day except Friday"},
        headers=headers,
    )
    assert answered.status_code == 200, answered.text
    schedule = (await needs_of(flow, hire_id))["schedule"]
    assert schedule["days"] == [0, 1, 2, 3, 4, 5]
    assert (schedule["start"], schedule["end"]) == ("12:00", "20:00")


async def test_free_model_still_reads_a_persian_answer(flow: Flow) -> None:
    flow.runtime.ai = free_model()
    _, headers = await flow.business("usr_ai_hours_fa")
    created = await flow.http.post(
        "/v1/hires", json={"text": "یه باریستا برای کافه می‌خوام، شیراز"}, headers=headers
    )
    hire_id = created.json()["hire_id"]
    answered = await flow.http.post(
        f"/v1/hires/{hire_id}/intake",
        json={"answer": "از ظهر تا ساعت هشت شب، همه‌ی روزها جز جمعه"},
        headers=headers,
    )
    assert answered.status_code == 200, answered.text
    schedule = (await needs_of(flow, hire_id))["schedule"]
    assert schedule["days"] == [0, 1, 2, 3, 4, 5]
    assert (schedule["start"], schedule["end"]) == ("12:00", "20:00")


async def test_free_model_rewrites_the_ad_within_the_facts(flow: Flow) -> None:
    _, headers = await flow.business("usr_ai_ad")
    body = await flow.intake(headers)
    hire_id = body["hire_id"]
    before = (await flow.http.get(f"/v1/hires/{hire_id}/ad", headers=headers)).json()
    flow.runtime.ai = free_model()
    rewritten = await flow.http.post(
        f"/v1/hires/{hire_id}/ad/regenerate",
        json={"instruction": "Make the title catchier and more upbeat"},
        headers=headers,
    )
    assert rewritten.status_code == 200, rewritten.text
    after = rewritten.json()
    assert after["version"] == before["version"] + 1
    assert after["checks"]["bias_flags"] == []
    assert after["checks"]["abuse_risk"] != "high"
    for channel, variant in after["variants"].items():
        assert "/j/" in variant["body"], channel
