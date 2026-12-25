from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from niroo_api.db import SYSTEM_TENANT, tenant_session
from niroo_api.models import Feedback, HireProject, OutboundMessage
from niroo_api.services import fairness, sweeps
from niroo_api.services.context import Actor, Ctx
from niroo_testkit import owner_headers

from ..conftest import Flow, service_headers

pytestmark = pytest.mark.integration
OPS = owner_headers("usr_ops", scope="niroo.ops")


async def sweep(flow: Flow, after: timedelta) -> dict[str, int]:
    async with tenant_session(flow.runtime.sessionmaker, SYSTEM_TENANT) as session:
        ctx = Ctx(
            session=session,
            rt=flow.runtime,
            actor=Actor("system", "sweeps", "Niroo"),
            now=datetime.now(UTC) + after,
        )
        return await sweeps.run_all(ctx)


async def test_counterfactual_checks_run_weekly_and_find_nothing(flow: Flow) -> None:
    _, headers = await flow.business()
    _, code = await flow.published(headers)
    await flow.screen(code, "Sara Karimi")
    await flow.screen(code, "Reza Ahmadi", strong=False)
    owner = await flow.http.get("/v1/ops/fairness/checks", headers=headers)
    assert owner.status_code == 403
    ran = await flow.http.post("/v1/ops/fairness/checks", headers=OPS)
    assert ran.status_code == 201, ran.text
    body = ran.json()
    assert body["sampled"] >= 2
    assert body["perturbations"] >= body["sampled"] * 6 * 2 * 20
    assert body["flips"] == 0
    assert fairness.FLIPS._value.get() == 0
    assert fairness.SAMPLED._value.get() == body["sampled"]
    assert (await sweep(flow, timedelta(days=1)))["fairness"] == 0
    assert (await sweep(flow, timedelta(days=8)))["fairness"] == 1
    listed = (await flow.http.get("/v1/ops/fairness/checks", headers=OPS)).json()
    assert len(listed) >= 2
    assert listed[0]["run_at"] > listed[1]["run_at"]


async def test_candidates_answer_one_anonymous_survey_after_the_hire(flow: Flow) -> None:
    biz, headers = await flow.business()
    hire_id, code = await flow.published(headers)
    candidate_id, _, _ = await flow.screen(code, "Mina Radan")
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        hire = await session.get(HireProject, hire_id)
        assert hire is not None
        hire.state = "completed"
        hire.completed_at = datetime.now(UTC)
    await sweep(flow, timedelta(hours=25))
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        survey = await session.scalar(
            select(OutboundMessage).where(
                OutboundMessage.candidate_id == candidate_id,
                OutboundMessage.kind == "fairness_survey",
            )
        )
    assert survey is not None
    assert "never shown to the employer" in survey.text
    assert survey.buttons[0][4]["data"] == f"fair:{hire_id}:5"
    chat = service_headers("niroo-chat", biz)
    first = await flow.http.post(
        f"/internal/v1/candidates/{candidate_id}/survey", json={"score": 4}, headers=chat
    )
    again = await flow.http.post(
        f"/internal/v1/candidates/{candidate_id}/survey", json={"score": 1}, headers=chat
    )
    assert first.json() == {"recorded": True}
    assert again.json() == {"recorded": False}
    invalid = await flow.http.post(
        f"/internal/v1/candidates/{candidate_id}/survey", json={"score": 9}, headers=chat
    )
    assert invalid.status_code == 422
    async with tenant_session(flow.runtime.sessionmaker, SYSTEM_TENANT) as session:
        rows = (
            await session.scalars(select(Feedback).where(Feedback.kind == "candidate_fairness"))
        ).all()
    assert all(r.hire_id is None and r.anonymous for r in rows)
    small = (await flow.http.get("/v1/ops/fairness/survey", headers=OPS)).json()
    if small["responses"] < small["minimum"]:
        assert small["average"] is None
        assert small["distribution"] is None
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        for n in range(25):
            session.add(
                Feedback(
                    id=f"fb_load_{n}",
                    tenant_id=biz,
                    kind="candidate_fairness",
                    score=5 if n % 2 else 3,
                    anonymous=True,
                )
            )
    full = (await flow.http.get("/v1/ops/fairness/survey", headers=OPS)).json()
    assert full["responses"] >= 26
    assert 3 <= full["average"] <= 5
    assert sum(full["distribution"].values()) == full["responses"]
