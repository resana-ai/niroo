from sqlalchemy import or_, select

from niroo_api import schemas
from niroo_api.models import (
    ActivityItem,
    Candidate,
    Decision,
    HireProject,
    PendingAction,
    ShortlistItem,
)
from niroo_api.services import approvals, candidates, views
from niroo_api.services.context import Ctx, get_or_404
from niroo_common.pagination import Page, decode_cursor, encode_cursor
from niroo_common.problems import Problem
from niroo_domain.autonomy import MemberRole, Power


async def listing(
    ctx: Ctx, *, hire_id: str | None, limit: int, cursor: str | None
) -> Page[schemas.ActivityOut]:
    stmt = select(ActivityItem).where(ActivityItem.tenant_id == ctx.tenant)
    if hire_id:
        stmt = stmt.where(ActivityItem.hire_id == hire_id)
    if cursor:
        at, row_id = decode_cursor(cursor)
        stmt = stmt.where(
            or_(ActivityItem.at < at, (ActivityItem.at == at) & (ActivityItem.id < row_id))
        )
    rows = (
        await ctx.session.scalars(
            stmt.order_by(ActivityItem.at.desc(), ActivityItem.id.desc()).limit(limit + 1)
        )
    ).all()
    nxt = encode_cursor(rows[limit - 1].at, rows[limit - 1].id) if len(rows) > limit else None
    items = [views.activity_out(r, ctx.now) for r in rows[:limit]]
    advances = {
        item.id: row.undo["decision_id"]
        for row, item in zip(rows[:limit], items, strict=True)
        if item.undoable and row.undo and row.undo.get("type") == "decision"
    }
    if advances:
        eligible = set(
            await ctx.session.scalars(
                select(Decision.id)
                .join(Candidate, Candidate.id == Decision.candidate_id)
                .where(
                    Decision.id.in_(list(advances.values())),
                    Decision.tenant_id == ctx.tenant,
                    Decision.type == "advance",
                    Decision.undone_at.is_(None),
                    Decision.decided_at > ctx.now - candidates.ADVANCE_WINDOW,
                    Decision.from_status == "screened",
                    Candidate.status == "shortlisted",
                )
            )
        )
        for item in items:
            if item.id in advances and advances[item.id] not in eligible:
                item.undoable = False
    return Page(items=items, next_cursor=nxt)


async def undo(ctx: Ctx, item_id: str) -> schemas.ActivityOut:
    ctx.require_power(None)
    item = await get_or_404(ctx.session, ActivityItem, item_id, label="activity")
    if (
        not item.undo
        or item.undone_at is not None
        or item.undoable_until is None
        or item.undoable_until < ctx.now
    ):
        raise Problem(409, "invalid-state-transition", "This action can't be undone anymore")
    kind = item.undo.get("type")
    if kind == "shortlist_choice":
        target = await get_or_404(
            ctx.session, ShortlistItem, item.undo["item_id"], label="shortlist item"
        )
        target.owner_choice = item.undo.get("previous")
    elif kind == "decision":
        decision = await get_or_404(
            ctx.session, Decision, item.undo["decision_id"], label="decision"
        )
        await candidates.restore_advance(ctx, decision)
    else:
        raise Problem(409, "invalid-state-transition", "unknown undo")
    item.undone_at = ctx.now
    await ctx.log("undone", f"Undone: {item.summary}", hire_id=item.hire_id)
    return views.activity_out(item, ctx.now)


async def approvals_listing(
    ctx: Ctx, *, status: str = "pending", requests: bool = False
) -> list[schemas.ApprovalOut]:
    """``requests``: also what an assistant prepared for this very person, who can confirm it only
    on the web; the bots and the assistant's own list leave it out."""
    rows = (
        await ctx.session.execute(
            select(PendingAction, HireProject)
            .outerjoin(HireProject, HireProject.id == PendingAction.hire_id)
            .where(
                PendingAction.tenant_id == ctx.tenant, PendingAction.status.in_(status.split(","))
            )
            .order_by(PendingAction.created_at.desc())
        )
    ).all()
    role = ctx.role
    powers = list(ctx.member.powers) if ctx.member else []
    out = []
    for pa, hire in rows:
        if pa.action == approvals.AGENT_REQUEST and not (
            requests and pa.payload.get("for_user") == ctx.actor.id
        ):
            continue
        can = (
            role is not MemberRole.VIEWER
            and approvals.can_decide(role, powers, pa)
            and ctx.actor.human
        )
        if (
            role is MemberRole.DELEGATE
            and pa.required_power
            and Power(pa.required_power).value not in powers
        ):
            continue
        out.append(approvals.approval_out(pa, hire, can=can))
    return out
