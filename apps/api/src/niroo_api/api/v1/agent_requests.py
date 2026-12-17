from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request, Response

from niroo_api import schemas
from niroo_api.api.deps import runtime
from niroo_api.db import tenant_session
from niroo_api.mcp.actions import confirm, too_old
from niroo_api.mcp.catalog import ACTIONS
from niroo_api.models import PendingAction
from niroo_api.services.approvals import AGENT_REQUEST, forget_values
from niroo_api.services.context import SYSTEM, Ctx
from niroo_common.problems import PROBLEM_RESPONSES, Problem
from niroo_common.security import Principal, bearer_token, require_scope

router = APIRouter(tags=["approvals"], responses=PROBLEM_RESPONSES)
Person = Annotated[Principal, Depends(require_scope("niroo.approvals:write"))]


async def _card(ctx: Ctx, principal: Principal, approval_id: str) -> PendingAction:
    card = await ctx.session.get(PendingAction, approval_id, with_for_update=True)
    if (
        card is None
        or card.tenant_id != principal.org_id
        or card.action != AGENT_REQUEST
        or card.payload.get("for_user") != principal.sub
    ):
        raise Problem(404, "not-found", "approval not found")
    return card


@router.post(
    "/approvals/{approval_id}/confirm",
    summary="Confirm what an assistant prepared for you",
    response_model=schemas.RequestConfirmed,
)
async def confirm_request(approval_id: str, request: Request, principal: Person) -> Any:
    if not principal.human:
        raise Problem(403, "requires-human", "Only a person can confirm this.")
    if not principal.org_id:
        raise Problem(422, "validation-error", "X-Resana-Org header (biz_…) is required")
    rt = runtime(request)
    async with tenant_session(rt.sessionmaker, principal.org_id) as session:
        ctx = Ctx(session=session, rt=rt, actor=SYSTEM)
        card = await _card(ctx, principal, approval_id)
        action = ACTIONS.get(str(card.payload.get("name")))
        if card.status != "pending" or too_old(card, ctx.now):
            raise Problem(409, "invalid-state-transition", "This card is out of date")
        if action is None or action.kind != "critical":
            raise Problem(409, "invalid-state-transition", "This request is no longer supported")
        card.status = "running"
        kept = dict(card.payload)
    done = False
    try:
        answer = await confirm(
            request.app,
            principal,
            {
                "Authorization": f"Bearer {bearer_token(request)}",
                "Accept-Language": request.headers.get("accept-language", ""),
                "X-Resana-Org": principal.org_id,
            },
            kept,
        )
        done = answer.is_success
    finally:
        async with tenant_session(rt.sessionmaker, principal.org_id) as session:
            ctx = Ctx(session=session, rt=rt, actor=SYSTEM)
            card = await _card(ctx, principal, approval_id)
            card.status = "executed" if done else "pending"
            if done:
                card.decided_by, card.decided_by_name = principal.sub, principal.name
                card.decided_at = card.executed_at = ctx.now
                forget_values(card)
    if not done:
        return Response(
            answer.content, status_code=answer.status_code, media_type="application/problem+json"
        )
    data: Any = answer.json() if answer.content else {}
    link = data.get("invite_url") if isinstance(data, dict) else None
    return schemas.RequestConfirmed(id=approval_id, status="executed", link=link)
