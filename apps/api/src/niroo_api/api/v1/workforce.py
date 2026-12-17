from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query

from niroo_api import schemas
from niroo_api.api.deps import biz
from niroo_api.services import workforce
from niroo_api.services.context import Ctx
from niroo_common.security import require_scope

router = APIRouter(tags=["workforce"])
Reader = Annotated[Ctx, biz("niroo.hires:read")]
Writer = Annotated[Ctx, biz("niroo.hires:write")]


@router.get(
    "/workforce",
    summary="Review staffing coverage, pending budgets or decision history",
    dependencies=[Depends(require_scope("niroo.candidates:read"))],
)
async def workforce_report(
    ctx: Reader,
    mode: schemas.StaffingMode = "coverage",
    as_of: date | None = None,
    branch: Annotated[str | None, Query(min_length=1, max_length=100)] = None,
    shift: schemas.Shift | None = None,
    hire_id: Annotated[str | None, Query(min_length=1, max_length=40)] = None,
    page: Annotated[int, Query(ge=1, le=100000)] = 1,
) -> schemas.StaffingReport:
    return await workforce.report(
        ctx, mode=mode, as_of=as_of, branch=branch, shift=shift, hire_id=hire_id, page=page
    )


@router.post(
    "/hires/{hire_id}/budgets",
    status_code=201,
    summary="Submit the project's seats and monthly costs for owner review",
)
async def submit_budget(
    ctx: Writer,
    hire_id: str,
    body: schemas.StaffingProposal,
    if_match: Annotated[str | None, Header()] = None,
) -> schemas.StaffingBudget:
    return schemas.StaffingBudget.model_validate(
        await workforce.submit(ctx, hire_id, body, if_match)
    )


@router.post(
    "/workforce/{plan_id}/decision", summary="Owner approves or rejects one unchanged budget"
)
async def decide_budget(
    ctx: Writer, plan_id: str, body: schemas.StaffingDecision
) -> schemas.StaffingBudget:
    return schemas.StaffingBudget.model_validate(await workforce.decide(ctx, plan_id, body))
