from typing import Annotated, Any

from fastapi import APIRouter, Depends, status

from niroo_api import schemas
from niroo_api.api.deps import UserCtx, ops_principal
from niroo_api.services import fairness as fairness_checks
from niroo_api.services import ops
from niroo_common.security import Principal

router = APIRouter(prefix="/ops", tags=["ops"])
Ops = Annotated[Principal, Depends(ops_principal)]


@router.get("/abuse-reports", summary="Suspicious-ad reports and abuse_detector flags")
async def abuse_reports(
    user: UserCtx, _: Ops, status: str | None = None
) -> list[schemas.AbuseReportOut]:
    ctx, _principal = user
    return await ops.abuse_reports(ctx, status)


@router.post(
    "/businesses/{business_id}/suspend", summary="Suspend: stop every project and take ads down"
)
async def suspend(
    business_id: str, body: schemas.SuspendIn, user: UserCtx, _: Ops
) -> schemas.StatusOut:
    ctx, _principal = user
    business = await ops.set_suspended(ctx, business_id, True, body.reason)
    return schemas.StatusOut(status=business.status)


@router.post("/businesses/{business_id}/reinstate")
async def reinstate(
    business_id: str, body: schemas.SuspendIn, user: UserCtx, _: Ops
) -> schemas.StatusOut:
    ctx, _principal = user
    business = await ops.set_suspended(ctx, business_id, False, body.reason)
    return schemas.StatusOut(status=business.status)


@router.get("/hires/{hire_id}/trace", summary="Masked agent trace for support (audited)")
async def trace(hire_id: str, user: UserCtx, _: Ops) -> dict[str, Any]:
    ctx, _principal = user
    return await ops.trace(ctx, hire_id)


@router.post(
    "/fairness/samples", summary="Sample shortlists for human review and counterfactual tests"
)
async def fairness(user: UserCtx, _: Ops) -> dict[str, Any]:
    ctx, _principal = user
    return await ops.fairness_sample(ctx)


@router.get("/fairness/checks", summary="Latest platform-wide counterfactual fairness checks")
async def fairness_checks_list(user: UserCtx, _: Ops) -> list[schemas.FairnessCheckOut]:
    ctx, _principal = user
    return await fairness_checks.checks(ctx)


@router.post(
    "/fairness/checks",
    status_code=status.HTTP_201_CREATED,
    summary="Run a counterfactual fairness check now",
)
async def fairness_check_run(user: UserCtx, _: Ops) -> schemas.FairnessCheckOut:
    ctx, _principal = user
    return schemas.FairnessCheckOut.model_validate(await fairness_checks.run_check(ctx))


@router.get(
    "/fairness/survey",
    summary="Anonymous candidate survey, reported only above the minimum sample",
)
async def fairness_survey(user: UserCtx, _: Ops) -> schemas.FairnessSurveyOut:
    ctx, _principal = user
    return await fairness_checks.survey(ctx)
