from typing import Any

from sqlalchemy import select

from niroo_api import schemas
from niroo_api.db import SYSTEM_TENANT, set_tenant
from niroo_api.models import (
    AbuseReport,
    ActivityItem,
    Assessment,
    Business,
    HireProject,
    PendingAction,
    Shortlist,
    ShortlistItem,
)
from niroo_api.services import hires
from niroo_api.services.context import Ctx, get_or_404
from niroo_common.problems import Problem
from niroo_domain.states import RUNNING, HireState


async def abuse_reports(ctx: Ctx, status: str | None) -> list[schemas.AbuseReportOut]:
    await set_tenant(ctx.session, SYSTEM_TENANT)
    stmt = select(AbuseReport).order_by(AbuseReport.created_at.desc()).limit(200)
    if status:
        stmt = stmt.where(AbuseReport.status == status)
    rows = (await ctx.session.scalars(stmt)).all()
    return [
        schemas.AbuseReportOut(
            id=r.id,
            hire_id=r.hire_id,
            source=r.source,
            reason=r.reason,
            details=r.details,
            status=r.status,
            created_at=r.created_at,
        )
        for r in rows
    ]


async def set_suspended(ctx: Ctx, business_id: str, suspended: bool, reason: str) -> Business:
    await set_tenant(ctx.session, business_id)
    business = await get_or_404(ctx.session, Business, business_id, label="business")
    ctx.business = business
    business.status = "suspended" if suspended else "active"
    business.version += 1
    if suspended:
        for hire in (
            await ctx.session.scalars(
                select(HireProject).where(
                    HireProject.business_id == business_id,
                    HireProject.state.in_([s.value for s in RUNNING]),
                )
            )
        ).all():
            hire.paused_from = hire.state
            hires.transition(hire, HireState.PAUSED)
            hire.collecting = False
            await ctx.log(
                "suspended", "Project paused because the business was suspended", hire_id=hire.id
            )
    await ctx.log(
        "ops", f"Business {'suspended' if suspended else 'reinstated'} by support: {reason}"
    )
    return business


async def trace(ctx: Ctx, hire_id: str) -> dict[str, Any]:
    await set_tenant(ctx.session, SYSTEM_TENANT)
    hire = await get_or_404(ctx.session, HireProject, hire_id, label="hire")
    await set_tenant(ctx.session, hire.tenant_id)
    activity = (
        await ctx.session.scalars(
            select(ActivityItem).where(ActivityItem.hire_id == hire_id).order_by(ActivityItem.at)
        )
    ).all()
    actions = (
        await ctx.session.scalars(
            select(PendingAction)
            .where(PendingAction.hire_id == hire_id)
            .order_by(PendingAction.created_at)
        )
    ).all()
    shortlists = (
        await ctx.session.scalars(select(Shortlist).where(Shortlist.hire_id == hire_id))
    ).all()
    return {
        "hire_id": hire.id,
        "state": hire.state,
        "steps": [{"at": a.at.isoformat(), "kind": a.kind, "actor": a.actor} for a in activity],
        "actions": [
            {
                "id": p.id,
                "action": p.action,
                "status": p.status,
                "created_at": p.created_at.isoformat(),
            }
            for p in actions
        ],
        "shortlists": [
            {"id": s.id, "playbook_version": s.playbook_version, "items": s.screened_count}
            for s in shortlists
        ],
    }


async def fairness_sample(ctx: Ctx, limit: int = 50) -> dict[str, Any]:
    await set_tenant(ctx.session, SYSTEM_TENANT)
    rows = (
        await ctx.session.scalars(
            select(ShortlistItem).order_by(ShortlistItem.id.desc()).limit(limit)
        )
    ).all()
    assessments = {
        a.candidate_id: a
        for a in (
            await ctx.session.scalars(
                select(Assessment).where(
                    Assessment.candidate_id.in_([r.candidate_id for r in rows])
                )
            )
        ).all()
    }
    if not rows:
        raise Problem(404, "not-found", "no shortlists yet")
    return {
        "count": len(rows),
        "items": [
            {
                "shortlist_item_id": r.id,
                "rank": r.rank,
                "band": r.band,
                "criteria": [c["criterion"] for c in assessments[r.candidate_id].criteria]
                if r.candidate_id in assessments
                else [],
            }
            for r in rows
        ],
        "note": "no names, phones or free text; criteria only",
    }
