from typing import Annotated, Any

from fastapi import APIRouter, status

from niroo_api import schemas
from niroo_api.api.deps import biz
from niroo_api.api.v1.public import chat_ticket
from niroo_api.services.context import Ctx
from niroo_common.ids import new_id
from niroo_common.platform import PlatformError, PlatformUnavailable
from niroo_common.problems import Problem

router = APIRouter(prefix="/chat", tags=["chat"])
Owner = Annotated[Ctx, biz("niroo.hires:write")]


def _human(ctx: Ctx) -> str:
    if not ctx.actor.human or ctx.member is None:
        raise Problem(403, "requires-human", "The owner chat is only for people, not agents.")
    return ctx.actor.id


@router.post(
    "/ticket",
    status_code=status.HTTP_201_CREATED,
    summary="Short-lived ticket for the owner's live chat WebSocket",
)
async def owner_ticket(ctx: Owner) -> schemas.ChatTicketOut:
    user = _human(ctx)
    return chat_ticket(
        ctx,
        conversation=f"own:{ctx.tenant}:{user}",
        party="owner",
        business_id=ctx.tenant,
        subject=user,
    )


@router.post("/messages", summary="Owner web chat turn (same agent as the Bale/Telegram bot)")
async def owner_message(body: schemas.OwnerChatIn, ctx: Owner) -> schemas.ChatReplyOut:
    user = _human(ctx)
    try:
        result: dict[str, Any] = await ctx.rt.chat.call(
            "POST",
            "/internal/v1/web-turns",
            json={
                "turn_id": new_id("turn"),
                "party": "owner",
                "conversation": f"own:{ctx.tenant}:{user}",
                "business_id": ctx.tenant,
                "user_id": user,
                "text": body.text,
                "action": body.action,
                "hire_id": body.hire_id,
            },
            timeout=50,
        )
    except PlatformError as exc:
        raise Problem(502, "upstream-error", "Niroo couldn't get a reply ready just now") from exc
    except PlatformUnavailable as exc:
        raise Problem(503, "upstream-unavailable") from exc
    return schemas.ChatReplyOut(
        messages=result.get("messages", []), context=result.get("context", {})
    )
