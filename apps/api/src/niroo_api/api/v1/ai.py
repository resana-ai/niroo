from typing import Annotated

from fastapi import APIRouter

from niroo_api import schemas
from niroo_api.api.deps import biz
from niroo_api.services import assist
from niroo_api.services.context import Ctx

router = APIRouter(tags=["ai"])
Reader = Annotated[Ctx, biz("niroo.hires:read")]


@router.post(
    "/ai/assist",
    summary="An AI read of what a page shows: a summary, next steps, an explanation, a label or a draft",
)
async def assist_page(ctx: Reader, body: schemas.AssistIn) -> schemas.AssistOut:
    return await assist.answer(ctx, body)


@router.post(
    "/ai/classify", summary="Sort up to 25 short texts into the given labels, with a reason each"
)
async def classify_items(ctx: Reader, body: schemas.SortIn) -> schemas.SortOut:
    return await assist.sort(ctx, body)
