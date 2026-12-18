"""Explicit owner-only handoff. A review is a snapshot, never a write payload."""

from datetime import datetime
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field

from niroo_api.models import HireProject
from niroo_api.services.context import Ctx
from niroo_common.platform import PlatformError, PlatformUnavailable
from niroo_common.problems import Problem
from niroo_domain.intake import HireNeeds
from niroo_domain.states import TERMINAL


class DraftReview(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    hire_id: str
    version: int
    org_id: str
    title: str
    city: str | None
    employment_type: Literal["part_time", "full_time"]
    headcount: int
    salary_min: int | None = None
    salary_max: int | None = None
    show_salary: bool = False


class KadrStatus(BaseModel):
    """Where the job made from a project stands. Counts only: Kadr never sends names."""

    connected: bool
    available: bool = True
    job_id: str | None = Field(default=None, pattern=r"^job_[A-Za-z0-9]{10,36}$")
    status: str | None = Field(default=None, max_length=30)
    headcount: int = 0
    applications: int = 0
    interviewing: int = 0
    offers: int = 0
    hired: int = 0
    updated_at: datetime | None = None


class Confirmation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    review: DraftReview
    confirm: Literal[True]


class Receipt(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    job_id: str = Field(pattern=r"^job_[A-Za-z0-9]{10,36}$")
    duplicate: bool


def review(ctx: Ctx, hire: HireProject) -> DraftReview:
    ctx.require_writable()
    ctx.require_owner()
    if (
        not ctx.actor.human
        or ctx.member is None
        or ctx.member.status != "active"
        or ctx.member.resana_user_id != ctx.actor.id
    ):
        raise Problem(403, "forbidden")
    settings = ctx.rt.settings
    if not settings.resana or not settings.kadr_api_url or not ctx.biz.resana_org_id:
        raise Problem(409, "kadr-not-connected")
    remaining = hire.headcount - hire.hired_count
    if hire.state in TERMINAL or not 1 <= remaining <= 500:
        raise Problem(409, "no-open-positions")
    needs = HireNeeds.from_dict(hire.needs)
    city = (needs.city or ctx.biz.city or "").strip() or None
    title = hire.role_title.strip()
    for value, limit in ((title, 120), (city, 60)):
        if value is not None and (
            not 2 <= len(value) <= limit
            or not any(ch.isalpha() for ch in value)
            or not all(ch.isalpha() or ch in " -+#()\u200c" for ch in value)
        ):
            raise Problem(422, "invalid-job-fields", "Use only a job title and city name")
    return DraftReview(
        hire_id=hire.id,
        version=hire.version,
        org_id=ctx.biz.resana_org_id,
        title=title,
        city=city,
        headcount=remaining,
        employment_type="part_time"
        if needs.schedule.employment_type == "part_time"
        else "full_time",
        salary_min=needs.salary.min_rial or None,
        salary_max=needs.salary.max_rial or None,
        show_salary=hire.show_salary,
    )


async def export(ctx: Ctx, hire: HireProject, body: Confirmation) -> Receipt:
    # Recheck the owner, org link and project together before crossing the service boundary.
    if not ctx.actor.human or ctx.member is None:
        raise Problem(403, "forbidden")
    ctx.require_owner()
    await ctx.session.refresh(ctx.biz, with_for_update={"read": True})
    await ctx.session.refresh(ctx.member, with_for_update={"read": True})
    await ctx.session.refresh(hire, with_for_update=True)
    snapshot = review(ctx, hire)
    if body.review != snapshot:
        raise Problem(412, "version-conflict", "Review the latest project before exporting")
    try:
        # Kadr verifies both product installations and owner membership with Core.
        token = await ctx.rt.platform.tokens.token("kadr", "kadr.projects:import")
        response = await ctx.rt.http.post(
            ctx.rt.settings.kadr_api_url.rstrip("/") + "/v1/project-imports/niroo",
            headers={"Authorization": f"Bearer {token}", "X-Resana-Org": snapshot.org_id},
            json={
                "user_id": ctx.actor.id,
                "hire_id": hire.id,
                "title": snapshot.title,
                "city": snapshot.city,
                "headcount": snapshot.headcount,
                "employment_type": snapshot.employment_type,
                **(
                    {
                        "salary_min": snapshot.salary_min,
                        "salary_max": snapshot.salary_max,
                        "show_salary": snapshot.show_salary,
                    }
                    if snapshot.salary_min or snapshot.salary_max
                    else {}
                ),
            },
            timeout=12,
            follow_redirects=False,
        )
        if response.status_code in {401, 403, 404}:
            raise Problem(403, "kadr-access-required")
        response.raise_for_status()
        receipt = Receipt.model_validate(response.json())
    except PlatformError as exc:
        raise Problem(409, "kadr-not-connected") from exc
    except (PlatformUnavailable, httpx.HTTPError, ValueError, KeyError) as exc:
        raise Problem(503, "kadr-unavailable") from exc
    if not receipt.duplicate:
        await ctx.log("kadr_draft_created", "Created a private Kadr job draft", hire_id=hire.id)
    return receipt


async def status(ctx: Ctx, hire: HireProject) -> KadrStatus:
    """Ask Kadr now. A Kadr that is down must not break the project page."""
    settings = ctx.rt.settings
    if not settings.resana or not settings.kadr_api_url or not ctx.biz.resana_org_id:
        return KadrStatus(connected=False)
    try:
        token = await ctx.rt.platform.tokens.token("kadr", "kadr.projects:import")
        response = await ctx.rt.http.get(
            f"{settings.kadr_api_url.rstrip('/')}/v1/project-imports/niroo/{hire.id}",
            headers={"Authorization": f"Bearer {token}", "X-Resana-Org": ctx.biz.resana_org_id},
            timeout=5,
            follow_redirects=False,
        )
        if response.status_code == 404:
            return KadrStatus(connected=True)
        response.raise_for_status()
        return KadrStatus.model_validate({**response.json(), "connected": True, "available": True})
    except PlatformError, PlatformUnavailable, httpx.HTTPError, ValueError, KeyError:
        return KadrStatus(connected=True, available=False)
