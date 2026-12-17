from typing import Annotated

from fastapi import APIRouter, status

from niroo_api import schemas
from niroo_api.api.deps import biz
from niroo_api.services import webhooks
from niroo_api.services.context import Ctx

router = APIRouter(tags=["webhooks"])
Owner = Annotated[Ctx, biz("niroo.settings:read")]
OwnerW = Annotated[Ctx, biz("niroo.settings:write")]


@router.get("/webhooks", summary="Webhook subscriptions for niroo.* events (Plus plan)")
async def list_webhooks(ctx: Owner) -> list[schemas.WebhookOut]:
    return await webhooks.listing(ctx)


@router.post(
    "/webhooks",
    status_code=status.HTTP_201_CREATED,
    summary="Subscribe an https address; the signing secret is shown once",
)
async def create_webhook(body: schemas.WebhookCreate, ctx: OwnerW) -> schemas.WebhookCreated:
    return await webhooks.create(ctx, body)


@router.delete("/webhooks/{webhook_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_webhook(webhook_id: str, ctx: OwnerW) -> None:
    await webhooks.remove(ctx, await webhooks.load(ctx, webhook_id))


@router.post("/webhooks/{webhook_id}/test", summary="Send a signed test event now")
async def test_webhook(webhook_id: str, ctx: OwnerW) -> schemas.WebhookTestOut:
    return await webhooks.test(ctx, await webhooks.load(ctx, webhook_id))


@router.get("/webhooks/{webhook_id}/deliveries", summary="The 50 most recent deliveries")
async def webhook_deliveries(webhook_id: str, ctx: Owner) -> list[schemas.WebhookDeliveryOut]:
    return await webhooks.deliveries(ctx, await webhooks.load(ctx, webhook_id))
