"""A project belongs to exactly one approved branch and shift on a given day."""

from datetime import date
from zoneinfo import ZoneInfo

from sqlalchemy import ColumnElement, Date, Select, and_, func, select
from sqlalchemy.dialects.postgresql import distinct_on

from niroo_api import schemas
from niroo_api.models import BusinessMember, Candidate, Decision, HireProject, StaffingPlan
from niroo_api.services import hires
from niroo_api.services.context import Ctx, check_if_match
from niroo_common.ids import new_id
from niroo_common.problems import Problem
from niroo_domain.autonomy import MemberRole, Power

PAGE_SIZE = 20


def today(ctx: Ctx) -> date:
    return ctx.now.astimezone(ZoneInfo(ctx.biz.timezone)).date()


def planner(ctx: Ctx) -> BusinessMember:
    if not ctx.actor.human or ctx.member is None:
        raise Problem(403, "forbidden")
    ctx.require_power(Power.PROJECT)
    return ctx.member


async def owner(ctx: Ctx) -> BusinessMember:
    member = await ctx.session.scalar(
        select(BusinessMember).where(
            BusinessMember.tenant_id == ctx.tenant,
            BusinessMember.business_id == ctx.tenant,
            BusinessMember.resana_user_id == ctx.biz.owner_user_id,
            BusinessMember.status == "active",
            BusinessMember.role == MemberRole.OWNER,
        )
    )
    if member is None:
        raise Problem(409, "invalid-state-transition", "No active budget approver")
    return member


def label(member: BusinessMember) -> str:
    # A user without a display name can still be identified by the last six membership characters.
    return member.display_name.strip() or member.id[-6:]


async def submit(
    ctx: Ctx, hire_id: str, body: schemas.StaffingProposal, if_match: str | None
) -> StaffingPlan:
    member = planner(ctx)
    approver = await owner(ctx)
    hire = await hires.load(ctx, hire_id)
    await ctx.session.refresh(hire, with_for_update=True)
    check_if_match(if_match, hire.version)
    if hire.state in hires.CLOSED_STATES:
        raise Problem(409, "hire-not-active")
    if body.effective_from < today(ctx):
        raise Problem(422, "validation-error", "A staffing proposal cannot start in the past")
    if (body.salary_rial + body.benefits_rial) * 12 * hire.headcount > 9_007_199_254_740_991:
        raise Problem(422, "validation-error", "Annual cost is outside the supported range")
    pending = await ctx.session.scalar(
        select(StaffingPlan.id).where(
            StaffingPlan.tenant_id == ctx.tenant,
            StaffingPlan.hire_id == hire.id,
            StaffingPlan.status == "pending",
        )
    )
    if pending:
        raise Problem(409, "invalid-state-transition", "Review the pending budget first")
    plan = StaffingPlan(
        **body.model_dump(),
        id=new_id("plan"),
        tenant_id=ctx.tenant,
        hire_id=hire.id,
        role_title=hire.role_title,
        seats=hire.headcount,
        requested_by=member.id,
        requester_name=label(member),
        approver_id=approver.id,
        approver_name=label(approver),
    )
    ctx.session.add(plan)
    await ctx.log(
        "budget_requested", "Staffing budget submitted", hire_id=hire.id, approval_ref=plan.id
    )
    await ctx.session.flush()
    return plan


def approvable(plan: StaffingPlan, hire: HireProject, approver: BusinessMember) -> bool:
    return (
        plan.status == "pending"
        and plan.approver_id == approver.id
        and hire.state not in hires.CLOSED_STATES
        and plan.seats == hire.headcount
        and plan.role_title == hire.role_title
    )


async def decide(ctx: Ctx, plan_id: str, body: schemas.StaffingDecision) -> StaffingPlan:
    member = planner(ctx)
    ctx.require_owner()
    approver = await owner(ctx)
    if member.id != approver.id:
        raise Problem(403, "forbidden")
    plan = await ctx.session.scalar(
        select(StaffingPlan)
        .where(StaffingPlan.id == plan_id, StaffingPlan.tenant_id == ctx.tenant)
        .with_for_update()
    )
    if not plan:
        raise Problem(404, "not-found")
    if plan.status != "pending":
        raise Problem(409, "invalid-state-transition", "A final decision has already been recorded")
    if body.decision == "approve":
        hire = await hires.load(ctx, plan.hire_id)
        await ctx.session.refresh(hire, with_for_update=True)
        if not approvable(plan, hire, approver):
            raise Problem(
                409,
                "invalid-state-transition",
                "Reject this changed project and request a fresh budget",
            )
        plan.status = "approved"
    else:
        plan.status = "rejected"
    plan.approver_id = member.id
    plan.approver_name = label(member)
    plan.decision_note = body.note or None
    plan.decided_at = ctx.now
    await ctx.log(
        "budget_" + plan.status,
        "Staffing budget " + plan.status,
        hire_id=plan.hire_id,
        approval_ref=plan.id,
    )
    return plan


def _starts(ctx: Ctx) -> ColumnElement[date]:
    return func.coalesce(
        Decision.start_date, func.timezone(ctx.biz.timezone, Decision.decided_at).cast(Date)
    )


def _with_hires[*Ts](
    base: Select[*Ts], ctx: Ctx, starts: ColumnElement[date], day: date
) -> Select[*Ts]:
    return base.outerjoin(
        Candidate,
        and_(
            Candidate.hire_id == HireProject.id,
            Candidate.tenant_id == ctx.tenant,
            Candidate.status == "hired",
        ),
    ).outerjoin(
        Decision,
        and_(
            Decision.candidate_id == Candidate.id,
            Decision.hire_id == HireProject.id,
            Decision.tenant_id == ctx.tenant,
            Decision.type == "hire",
            Decision.undone_at.is_(None),
            starts <= day,
        ),
    )


def _criteria(
    ctx: Ctx,
    mode: schemas.StaffingMode,
    day: date,
    branch: str | None,
    shift: schemas.Shift | None,
    hire_id: str | None,
) -> list[ColumnElement[bool]]:
    conditions: list[ColumnElement[bool]] = [
        StaffingPlan.tenant_id == ctx.tenant,
        HireProject.business_id == ctx.tenant,
    ]
    if mode == "coverage":
        # Apply location filters *after* resolving transfers. Otherwise a superseded
        # assignment in another branch would survive the branch filter.
        effective = (
            select(StaffingPlan.id)
            .where(
                StaffingPlan.tenant_id == ctx.tenant,
                StaffingPlan.status == "approved",
                StaffingPlan.effective_from <= day,
                func.timezone(ctx.biz.timezone, StaffingPlan.decided_at).cast(Date) <= day,
            )
            .ext(distinct_on(StaffingPlan.hire_id))
            .order_by(
                StaffingPlan.hire_id,
                StaffingPlan.effective_from.desc(),
                StaffingPlan.decided_at.desc(),
                StaffingPlan.id.desc(),
            )
        )
        conditions.extend([StaffingPlan.id.in_(effective), HireProject.state != "cancelled"])
    elif mode == "pending":
        conditions.append(StaffingPlan.status == "pending")
    if hire_id:
        conditions.append(StaffingPlan.hire_id == hire_id)
    if branch:
        conditions.append(StaffingPlan.branch == branch)
    if shift:
        conditions.append(StaffingPlan.shift == shift)
    return conditions


async def staffing_totals(
    ctx: Ctx, day: date | None, branch: str | None, shift: schemas.Shift | None
) -> dict[str, int | str]:
    """An authorized assistant can read the counts without getting names or wage details."""
    if not ctx.member:
        raise Problem(403, "forbidden")
    ctx.require_power(Power.PROJECT)
    day = day or today(ctx)
    conditions = _criteria(ctx, "coverage", day, branch, shift, None)
    counts = (
        _with_hires(
            select(StaffingPlan.seats, func.count(Decision.id).label("filled"))
            .join(HireProject)
            .where(*conditions),
            ctx,
            _starts(ctx),
            day,
        )
        .group_by(StaffingPlan.id)
        .subquery()
    )
    seats, active, gaps = (
        await ctx.session.execute(
            select(
                func.sum(counts.c.seats),
                func.sum(counts.c.filled),
                func.sum(func.greatest(0, counts.c.seats - counts.c.filled)),
            )
        )
    ).one()
    return {
        "as_of": day.isoformat(),
        "approved_seats": int(seats or 0),
        "active_hires": int(active or 0),
        "shortfall": int(gaps or 0),
    }


async def report(
    ctx: Ctx,
    *,
    mode: schemas.StaffingMode,
    as_of: date | None,
    branch: str | None,
    shift: schemas.Shift | None,
    hire_id: str | None,
    page: int,
) -> schemas.StaffingReport:
    member = planner(ctx)
    approver = await owner(ctx)
    day = as_of or today(ctx)
    conditions = _criteria(ctx, mode, day, branch, shift, hire_id)
    matched = select(StaffingPlan.id).join(HireProject).where(*conditions)
    total = await ctx.session.scalar(select(func.count()).select_from(matched.subquery())) or 0
    pages = max(1, -(-total // PAGE_SIZE))
    current = min(page, pages)
    base = (
        select(StaffingPlan, HireProject)
        .join(HireProject)
        .where(*conditions)
        .order_by(StaffingPlan.created_at.desc(), StaffingPlan.id.desc())
        .limit(PAGE_SIZE)
        .offset((current - 1) * PAGE_SIZE)
    )
    items: list[schemas.StaffingRow] = []
    seats = active = shortfall = 0
    if mode == "coverage":
        starts = _starts(ctx)
        count = func.count(Decision.id)
        roster = func.jsonb_agg(
            func.jsonb_build_object(
                "candidate_id", Candidate.id, "name", Candidate.display_name, "starts", starts
            )
        ).filter(Decision.id.is_not(None))
        coverage = (
            _with_hires(base, ctx, starts, day)
            .group_by(StaffingPlan.id, HireProject.id)
            .add_columns(
                roster,
                func.sum(StaffingPlan.seats).over(),
                func.sum(count).over(),
                func.sum(func.greatest(0, StaffingPlan.seats - count)).over(),
            )
        )
        for budget, _, records, approved, filled, gaps in await ctx.session.execute(coverage):
            seats, active, shortfall = int(approved), int(filled), int(gaps)
            staff = sorted(
                (schemas.StaffedHire.model_validate(r) for r in records or []),
                key=lambda x: (x.starts, x.candidate_id),
            )
            items.append(
                schemas.StaffingRow(
                    budget=schemas.StaffingBudget.model_validate(budget),
                    hires=staff,
                    can_approve=False,
                )
            )
    else:
        for budget, hire in await ctx.session.execute(base):
            items.append(
                schemas.StaffingRow(
                    budget=schemas.StaffingBudget.model_validate(budget),
                    hires=[],
                    can_approve=member.id == approver.id and approvable(budget, hire, approver),
                )
            )
    pending = await ctx.session.scalar(
        select(func.count(StaffingPlan.id)).where(
            StaffingPlan.tenant_id == ctx.tenant, StaffingPlan.status == "pending"
        )
    )
    branches = await ctx.session.scalars(
        select(StaffingPlan.branch)
        .where(StaffingPlan.tenant_id == ctx.tenant)
        .distinct()
        .order_by(StaffingPlan.branch)
    )
    return schemas.StaffingReport(
        mode=mode,
        today=today(ctx),
        as_of=day,
        branches=list(branches),
        approver_name=label(approver),
        is_approver=member.id == approver.id,
        pending_count=pending or 0,
        page=current,
        pages=pages,
        total=total,
        approved_seats=seats,
        active_hires=active,
        shortfall=shortfall,
        items=items,
    )
