from typing import Annotated

from fastapi import APIRouter, Depends, Header, Response, status

from niroo_api import schemas
from niroo_api.api.deps import UserCtx, biz
from niroo_api.services import business, config
from niroo_api.services.context import Ctx, etag
from niroo_common.security import Principal, current_principal

router = APIRouter(tags=["business"])
Owner = Annotated[Ctx, biz("niroo.settings:read")]
OwnerW = Annotated[Ctx, biz("niroo.settings:write")]
Reader = Annotated[Ctx, biz("niroo.hires:read")]
Interviews = Annotated[Ctx, biz("niroo.interviews:write")]
InterviewsR = Annotated[Ctx, biz("niroo.interviews:read")]


@router.get("/me", summary="Current user and their businesses")
async def get_me(user: UserCtx) -> schemas.MeOut:
    ctx, principal = user
    return await business.me(ctx, principal)


@router.post(
    "/me/link-tokens",
    status_code=status.HTTP_201_CREATED,
    summary="One-time deep link to connect Bale or Telegram",
)
async def create_link_token(user: UserCtx) -> schemas.LinkTokenOut:
    ctx, principal = user
    return await business.link_token(ctx, principal)


@router.post(
    "/business", status_code=status.HTTP_201_CREATED, summary="Create a business (the tenant)"
)
async def create_business(
    body: schemas.BusinessCreate, user: UserCtx, response: Response
) -> schemas.BusinessOut:
    ctx, principal = user
    created = await business.create(ctx, principal, body)
    response.headers["ETag"] = etag(created.version)
    return business.business_out(created)


@router.put(
    "/business/resana-org",
    summary="Link the business to its Resana company (Niroo on the Resana stack)",
)
async def link_resana_org(
    body: schemas.ResanaOrgLink,
    ctx: OwnerW,
    principal: Annotated[Principal, Depends(current_principal)],
    response: Response,
) -> schemas.BusinessOut:
    linked = await business.link_resana_org(ctx, principal, body.org_id)
    response.headers["ETag"] = etag(linked.version)
    return business.business_out(linked)


@router.get("/business", summary="Business profile")
async def get_business(ctx: Reader, response: Response) -> schemas.BusinessOut:
    response.headers["ETag"] = etag(ctx.biz.version)
    return business.business_out(ctx.biz)


@router.patch("/business", summary="Edit the business profile")
async def patch_business(
    body: schemas.BusinessPatch,
    ctx: OwnerW,
    response: Response,
    if_match: Annotated[str | None, Header()] = None,
) -> schemas.BusinessOut:
    updated = await business.patch(ctx, body, if_match)
    response.headers["ETag"] = etag(updated.version)
    return business.business_out(updated)


@router.get("/business/members", summary="The owner and their team")
async def list_members(ctx: Owner) -> list[schemas.MemberOut]:
    ctx.require_owner()
    return await business.members(ctx)


@router.post(
    "/business/members",
    status_code=status.HTTP_201_CREATED,
    summary="Invite a teammate with a one-time link",
)
async def invite_member(body: schemas.MemberInvite, ctx: OwnerW) -> schemas.MemberInviteOut:
    return await business.invite(ctx, body)


@router.post("/business/members/invitation", summary="Look at an invitation before accepting it")
async def read_invitation(body: schemas.InviteAccept, user: UserCtx) -> schemas.InvitationOut:
    ctx, principal = user
    return await business.invitation(ctx, principal, body.token)


@router.post("/business/members/accept", summary="Accept a team invitation")
async def accept_invite(body: schemas.InviteAccept, user: UserCtx) -> schemas.MemberOut:
    ctx, principal = user
    member = await business.accept_invite(ctx, principal, body.token)
    return schemas.MemberOut.model_validate(member)


@router.patch("/business/members/{member_id}", summary="Change an approver's powers")
async def patch_member(member_id: str, body: schemas.MemberPatch, ctx: OwnerW) -> schemas.MemberOut:
    return schemas.MemberOut.model_validate(
        await business.update_member(ctx, member_id, list(body.powers))
    )


@router.delete(
    "/business/members/{member_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove a teammate (access ends now)",
)
async def delete_member(member_id: str, ctx: OwnerW) -> None:
    await business.remove_member(ctx, member_id)


@router.get("/channels/bots", summary="Bot usernames to add as channel admin")
async def channel_bots(ctx: Owner) -> schemas.BotsOut:
    return schemas.BotsOut(bale=ctx.rt.settings.bale_bot, telegram=ctx.rt.settings.telegram_bot)


@router.get("/channels", summary="The business's own Bale/Telegram channels")
async def list_channels(ctx: Owner) -> list[schemas.ChannelOut]:
    ctx.require_owner()
    return await business.channels(ctx)


@router.post(
    "/channels",
    status_code=status.HTTP_201_CREATED,
    summary="Connect a channel after verifying the bot is an admin",
)
async def connect_channel(body: schemas.ChannelCreate, ctx: OwnerW) -> schemas.ChannelOut:
    return schemas.ChannelOut.model_validate(await business.connect_channel(ctx, body))


@router.delete(
    "/channels/{channel_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Disconnect a channel"
)
async def disconnect_channel(channel_id: str, ctx: OwnerW) -> None:
    await business.disconnect_channel(ctx, channel_id)


@router.get("/settings/autonomy", tags=["settings"])
async def get_autonomy(ctx: Owner) -> schemas.AutonomyIO:
    return await config.autonomy(ctx)


@router.put("/settings/autonomy", tags=["settings"])
async def put_autonomy(body: schemas.AutonomyIO, ctx: OwnerW) -> schemas.AutonomyIO:
    return await config.put_autonomy(ctx, body)


@router.get("/settings/availability", tags=["settings"], summary="Interview hours")
async def get_availability(ctx: InterviewsR) -> schemas.AvailabilityOut:
    return await config.get_availability(ctx)


@router.put(
    "/settings/availability",
    tags=["settings"],
    summary="Set interview hours from text (“Saturday and Sunday, 4 to 7 pm”) or slots",
)
async def put_availability(
    body: schemas.AvailabilityIn, ctx: Interviews
) -> schemas.AvailabilityOut:
    return await config.put_availability(ctx, body)


@router.get("/settings/templates", tags=["settings"])
async def get_templates(ctx: Owner) -> schemas.TemplatesIO:
    return await config.templates(ctx)


@router.put("/settings/templates", tags=["settings"])
async def put_templates(body: schemas.TemplatesIO, ctx: OwnerW) -> schemas.TemplatesIO:
    return await config.put_templates(ctx, body)


@router.get("/settings/notifications", tags=["settings"])
async def get_notifications(ctx: Reader) -> schemas.NotificationsIO:
    return await config.notifications(ctx)


@router.patch("/settings/notifications", tags=["settings"])
async def patch_notifications(
    body: schemas.NotificationsPatch, ctx: Reader
) -> schemas.NotificationsIO:
    return await config.patch_notifications(ctx, body)


@router.get("/settings/calendar", tags=["settings"])
async def get_calendar(ctx: Owner) -> schemas.CalendarIO:
    return await config.calendar(ctx)


@router.put("/settings/calendar", tags=["settings"])
async def put_calendar(body: schemas.CalendarIO, ctx: OwnerW) -> schemas.CalendarIO:
    return await config.put_calendar(ctx, body)


@router.get("/memory", tags=["settings"], summary="What the agent remembers about this business")
async def get_memory(ctx: Owner) -> list[schemas.MemoryItemOut]:
    return await config.memory(ctx)


@router.delete("/memory/{item_id}", tags=["settings"], status_code=status.HTTP_204_NO_CONTENT)
async def delete_memory(item_id: str, ctx: OwnerW) -> None:
    await config.forget(ctx, item_id)
