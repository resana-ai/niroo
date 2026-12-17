import time
from typing import Annotated

from fastapi import APIRouter, Query, Response, status
from sqlalchemy import select

from niroo_api import schemas
from niroo_api.api.deps import PublicCtx, biz
from niroo_api.db import set_tenant
from niroo_api.models import Export, HireProject, PendingAction
from niroo_api.services import activity, approvals, billing
from niroo_api.services.context import Ctx, get_or_404
from niroo_common.pagination import Page
from niroo_common.problems import Problem

router = APIRouter()
Approver = Annotated[Ctx, biz("niroo.approvals:write")]
Reader = Annotated[Ctx, biz("niroo.hires:read")]
Writer = Annotated[Ctx, biz("niroo.hires:write")]
Billing = Annotated[Ctx, biz("niroo.billing:write")]
Exports = Annotated[Ctx, biz("niroo.exports:write")]


@router.get("/approvals", tags=["approvals"], summary="Approval cards waiting for you")
async def list_approvals(
    ctx: Approver, status_: Annotated[str, Query(alias="status")] = "pending"
) -> list[schemas.ApprovalOut]:
    return await activity.approvals_listing(ctx, status=status_, requests=True)


@router.post(
    "/approvals/{approval_id}/decision",
    tags=["approvals"],
    summary="Approve, edit-and-approve or reject a card (human only)",
)
async def decide_approval(
    approval_id: str, body: schemas.ApprovalDecisionIn, ctx: Approver
) -> schemas.ApprovalDecisionOut:
    pa = await get_or_404(ctx.session, PendingAction, approval_id, label="approval")
    if pa.tenant_id != ctx.tenant:
        raise Problem(404, "not-found")
    await approvals.decide(ctx, pa, body.decision, body.payload)
    return schemas.ApprovalDecisionOut(
        id=pa.id, status=pa.status, executed=pa.executed_at is not None
    )


@router.get("/approvals/{approval_id}", tags=["approvals"])
async def get_approval(approval_id: str, ctx: Approver) -> schemas.ApprovalOut:
    pa = await get_or_404(ctx.session, PendingAction, approval_id, label="approval")
    if pa.action == approvals.AGENT_REQUEST and pa.payload.get("for_user") != ctx.actor.id:
        raise Problem(404, "not-found", "approval not found")
    hire = await ctx.session.get(HireProject, pa.hire_id) if pa.hire_id else None
    can = ctx.actor.human and approvals.can_decide(
        ctx.role, list(ctx.member.powers) if ctx.member else [], pa
    )
    return approvals.approval_out(pa, hire, can=can)


@router.get("/activity", tags=["activity"], summary="What Niroo did — the action ledger")
async def list_activity(
    ctx: Reader,
    hire_id: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
    cursor: str | None = None,
) -> Page[schemas.ActivityOut]:
    return await activity.listing(ctx, hire_id=hire_id, limit=limit, cursor=cursor)


@router.post(
    "/activity/{item_id}/undo",
    tags=["activity"],
    summary="Undo a reversible action within 10 minutes",
)
async def undo_activity(item_id: str, ctx: Writer) -> schemas.ActivityOut:
    return await activity.undo(ctx, item_id)


@router.get("/billing/plan", tags=["billing"])
async def get_plan(ctx: Billing) -> schemas.PlanOut:
    return await billing.plan(ctx)


@router.post(
    "/billing/checkout",
    tags=["billing"],
    status_code=status.HTTP_201_CREATED,
    summary="Payment link for a project, an extension or Plus",
)
async def checkout(body: schemas.CheckoutIn, ctx: Billing) -> schemas.CheckoutOut:
    return await billing.checkout(ctx, body)


@router.post(
    "/exports",
    tags=["exports"],
    status_code=status.HTTP_201_CREATED,
    summary="Project PDF, candidates CSV or a full archive",
)
async def create_export(body: schemas.ExportIn, ctx: Exports) -> schemas.ExportOut:
    return billing.export_out(ctx, await billing.create_export(ctx, body))


@router.get("/exports/{export_id}", tags=["exports"], summary="Status and a 24-hour link")
async def get_export(export_id: str, ctx: Exports) -> schemas.ExportOut:
    return billing.export_out(ctx, await billing.load_export(ctx, export_id))


@router.get(
    "/exports/{export_id}/file", tags=["exports"], response_class=Response, include_in_schema=False
)
async def download_export(export_id: str, ctx: PublicCtx, e: int, s: str) -> Response:
    if not billing.verify_export(
        ctx.rt.settings.link_secret.get_secret_value(), export_id, e, s, time.time()
    ):
        raise Problem(410, "candidate-link-expired", "This export link has expired")
    row = await ctx.session.scalar(select(Export).where(Export.id == export_id))
    if row is None or row.content is None:
        raise Problem(404, "not-found")
    await set_tenant(ctx.session, row.tenant_id)
    return Response(
        content=row.content,
        media_type=row.content_type,
        headers={"Content-Disposition": f'attachment; filename="{row.file_name}"'},
    )
