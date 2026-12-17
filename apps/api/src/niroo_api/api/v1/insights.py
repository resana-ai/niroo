from typing import Annotated

from fastapi import APIRouter, Query

from niroo_api import schemas
from niroo_api.api.deps import biz
from niroo_api.services import insights
from niroo_api.services.context import Ctx
from niroo_common.problems import Problem
from niroo_domain.insights import PERIODS

router = APIRouter(tags=["insights"])
Reader = Annotated[Ctx, biz("niroo.hires:read")]


@router.get("/insights", summary="How hiring went over the last 30, 90 or 365 days")
async def get_insights(
    ctx: Reader,
    days: Annotated[int, Query(json_schema_extra={"enum": sorted(PERIODS)})] = 90,
) -> schemas.InsightsOut:
    if days not in PERIODS:
        raise Problem(422, "validation-error", "days must be 30, 90 or 365")
    return await insights.overview(ctx, days)
