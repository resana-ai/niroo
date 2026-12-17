from typing import Annotated

from fastapi import APIRouter, status

from niroo_api import schemas
from niroo_api.api.deps import biz
from niroo_api.services import talent
from niroo_api.services.context import Ctx

router = APIRouter(tags=["talent pool"])
Owner = Annotated[Ctx, biz("niroo.settings:read")]
OwnerW = Annotated[Ctx, biz("niroo.settings:write")]


@router.get("/pool", summary="Past candidates who agreed to hear about future openings")
async def list_pool(ctx: Owner) -> list[schemas.PoolEntryOut]:
    return await talent.listing(ctx)


@router.delete("/pool/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_pool_entry(entry_id: str, ctx: OwnerW) -> None:
    await talent.remove(ctx, entry_id)
