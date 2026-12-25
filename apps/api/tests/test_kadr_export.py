from collections.abc import Callable
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import AsyncMock

import httpx
import pytest
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from niroo_api.models import Business, BusinessMember, HireProject
from niroo_api.runtime import Runtime
from niroo_api.services.context import Actor, Ctx
from niroo_api.services.kadr import Confirmation, Receipt, review, status
from niroo_api.settings import Settings
from niroo_common.problems import Problem


def project() -> tuple[Ctx, HireProject]:
    rt = Runtime.__new__(Runtime)
    rt.settings = Settings(platform="resana", kadr_api_url="https://kadr.example/api")
    owner = Actor("user", "usr_0123456789")
    ctx = Ctx(
        session=cast(AsyncSession, None),
        rt=rt,
        actor=owner,
        business=Business(id="biz_123", status="active", city="Tehran", resana_org_id="org_123"),
        member=BusinessMember(role="owner", status="active", resana_user_id=owner.id),
    )
    hire = HireProject(
        show_salary=True,
        id="hire_123",
        role_title="باریستا",
        version=5,
        state="intake",
        headcount=4,
        hired_count=1,
        needs={
            "city": "شیراز",
            "schedule": {"employment_type": "part_time"},
            "area": "sample private address",
            "salary": {},
            "duties": ["sample internal text"],
        },
    )
    return ctx, hire


def test_only_remaining_positions_and_public_job_fields_are_reviewed() -> None:
    ctx, hire = project()
    snapshot = review(ctx, hire)
    assert snapshot.model_dump() == {
        "hire_id": hire.id,
        "version": 5,
        "org_id": "org_123",
        "title": "باریستا",
        "city": "شیراز",
        "employment_type": "part_time",
        "headcount": 3,
        "salary_min": None,
        "salary_max": None,
        "show_salary": snapshot.show_salary,
    }
    with pytest.raises(ValidationError):
        Confirmation.model_validate({"review": snapshot, "confirm": False})
    with pytest.raises(ValidationError):
        Receipt.model_validate({"job_id": "../other", "duplicate": False})


@pytest.mark.parametrize("actor", ["agent", "service", "system"])
def test_automation_cannot_approve_a_project(actor: str) -> None:
    ctx, hire = project()
    ctx.actor = Actor(actor, ctx.actor.id)
    with pytest.raises(Problem, match="forbidden"):
        review(ctx, hire)


def test_no_link_no_authorization_or_no_vacancies() -> None:
    ctx, hire = project()
    assert ctx.member
    ctx.member.role = "delegate"
    with pytest.raises(Problem, match="forbidden"):
        review(ctx, hire)
    ctx.member.role = "owner"
    ctx.member.status = "removed"
    with pytest.raises(Problem, match="forbidden"):
        review(ctx, hire)
    ctx.member.status = "active"
    hire.state = "completed"
    with pytest.raises(Problem, match="no-open-positions"):
        review(ctx, hire)
    hire.state = "collecting"
    hire.hired_count = 4
    with pytest.raises(Problem, match="no-open-positions"):
        review(ctx, hire)
    ctx.biz.resana_org_id = None
    with pytest.raises(Problem, match="kadr-not-connected"):
        review(ctx, hire)


@pytest.mark.parametrize(
    "title", ["0912", "۰۹۱۲", "Sales a@example.org", "Sales\nmanager", "https://example.org"]
)
def test_blocks_contact_fields(title: str) -> None:
    ctx, hire = project()
    hire.role_title = title
    with pytest.raises(Problem, match="invalid-job-fields"):
        review(ctx, hire)


@pytest.mark.parametrize(
    "url",
    [
        "http://kadr.example",
        "http://[2001:db8::1]",
        "https://kadr.example?query=1",
        "https://user@kadr.example",
    ],
)
def test_rejects_unsafe_receiver_configuration(url: str) -> None:
    with pytest.raises(ValidationError):
        Settings(kadr_api_url=url)


def answering(ctx: Ctx, handler: Callable[[httpx.Request], httpx.Response]) -> httpx.AsyncClient:
    http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    ctx.rt.http = http
    ctx.rt.platform = cast(
        Any, SimpleNamespace(tokens=SimpleNamespace(token=AsyncMock(return_value="partner")))
    )
    return http


def test_the_owner_reviews_the_budget_before_it_leaves() -> None:
    ctx, hire = project()
    hire.show_salary = False
    hire.needs = {**hire.needs, "salary": {"min_rial": 200_000_000, "max_rial": 260_000_000}}
    snapshot = review(ctx, hire)
    assert (snapshot.salary_min, snapshot.salary_max) == (200_000_000, 260_000_000)
    assert snapshot.show_salary is False


async def test_the_status_of_the_kadr_job_comes_back_to_the_project() -> None:
    ctx, hire = project()
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(
            200,
            json={
                "job_id": "job_0123456789",
                "status": "open",
                "headcount": 3,
                "applications": 12,
                "interviewing": 4,
                "offers": 1,
                "hired": 1,
                "updated_at": "2026-12-20T08:00:00Z",
            },
        )

    async with answering(ctx, handler):
        out = await status(ctx, hire)
    assert (out.connected, out.available, out.status) == (True, True, "open")
    assert (out.applications, out.interviewing, out.offers, out.hired) == (12, 4, 1, 1)
    assert seen[0].url.path == "/api/v1/project-imports/niroo/hire_123"
    assert seen[0].headers["x-resana-org"] == "org_123"
    assert seen[0].headers["authorization"] == "Bearer partner"


async def test_a_project_that_was_not_sent_and_a_kadr_that_is_down() -> None:
    for code, available in ((404, True), (403, False), (500, False)):
        ctx, hire = project()
        async with answering(ctx, lambda _, code=code: httpx.Response(code, json={})):
            out = await status(ctx, hire)
        assert out.connected is True
        assert out.available is available, code
        assert out.job_id is None


async def test_without_a_company_link_kadr_is_not_asked() -> None:
    ctx, hire = project()
    ctx.biz.resana_org_id = None
    assert (await status(ctx, hire)).connected is False
