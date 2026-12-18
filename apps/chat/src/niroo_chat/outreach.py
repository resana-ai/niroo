from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Header, Request
from pydantic import BaseModel, Field

from niroo_chat import channels
from niroo_chat.channels import message
from niroo_chat.runtime import Runtime
from niroo_common.integrations.messengers import BotApiError, BotUnavailable, MessengerBot
from niroo_common.kv import as_text
from niroo_common.problems import Problem
from niroo_common.security import Principal, require_service
from niroo_common.telemetry import get_logger

router = APIRouter(prefix="/internal/v1", include_in_schema=False)
Api = Annotated[Principal, Depends(require_service("niroo-api"))]
Sourcing = Annotated[Principal, Depends(require_service("niroo-sourcing", "niroo-api"))]
log = get_logger("niroo.chat.outreach")
ADMIN = frozenset({"administrator", "creator"})
PUBLIC_HOSTS = {"telegram": "https://t.me", "bale": "https://ble.ir"}
CODE = "Your Niroo verification code: {code}\nDon't share it with anyone; Niroo will never ask you for it."


def runtime_of(request: Request) -> Runtime:
    rt: Runtime = request.app.state.runtime
    return rt


def bot_for(rt: Runtime, platform: str) -> MessengerBot:
    bot = rt.bots.get(platform)
    if bot is None:
        raise Problem(503, "channel-unavailable", f"The {platform.capitalize()} bot isn't set up.")
    return bot


class CodeIn(BaseModel):
    phone: str = Field(min_length=8, max_length=20)
    code: str = Field(pattern=r"^\d{4,8}$")
    purpose: str = Field(max_length=40)
    business_id: str | None = None
    candidate_id: str | None = None


@router.post("/notify/code")
async def notify_code(body: CodeIn, request: Request, _: Api) -> dict[str, Any]:
    rt = runtime_of(request)
    text = CODE.format(code=body.code)
    if await channels.send_code(rt, body.phone, body.code, text):
        return {"sent_via": "sms"}
    conv = await rt.store.by_candidate(body.candidate_id) if body.candidate_id else None
    if conv is not None and conv.chat_ref and conv.channel in rt.bots:
        key = f"code:{body.candidate_id}:{body.code}"
        if await channels.to_platform(rt, conv.channel, conv.chat_ref, message(text), key=key):
            return {"sent_via": conv.channel}
    raise Problem(
        503, "otp-undeliverable", "Neither SMS nor a messenger is available to send the code."
    )


class VerifyIn(BaseModel):
    platform: Literal["telegram", "bale"]
    handle: str = Field(min_length=3, max_length=120, pattern=r"^@?[A-Za-z0-9_]{3,64}$")


@router.post("/channels/verify")
async def verify_channel(
    body: VerifyIn,
    request: Request,
    _: Api,
    x_niroo_business: Annotated[str | None, Header()] = None,
) -> dict[str, Any]:
    rt = runtime_of(request)
    bot = bot_for(rt, body.platform)
    handle = "@" + body.handle.lstrip("@")
    try:
        chat = await bot.chat(handle)
        me = await bot.me()
        member = await bot.member(chat["id"], int(me["id"]))
    except BotUnavailable as exc:
        raise Problem(503, "channel-unavailable") from exc
    except BotApiError as exc:
        raise Problem(
            422,
            "channel-bot-not-admin",
            "Channel not found, or the Niroo bot isn't a member of it.",
        ) from exc
    admin = member.get("status") in ADMIN and member.get("can_post_messages", True) is not False
    log.info("channel.verified", platform=body.platform, business=x_niroo_business, admin=admin)
    return {
        "bot_is_admin": admin,
        "title": str(chat.get("title") or handle),
        "connection_id": str(chat["id"]),
        "username": chat.get("username"),
    }


class PostIn(BaseModel):
    platform: Literal["telegram", "bale"]
    connection_id: str = Field(min_length=1, max_length=64)
    text: str = Field(min_length=1, max_length=8000)
    buttons: list[list[dict[str, str]]] = Field(default_factory=list)
    idempotency_key: str = Field(min_length=1, max_length=120)


@router.post("/channels/post")
async def post_to_channel(body: PostIn, request: Request, _: Sourcing) -> dict[str, Any]:
    rt = runtime_of(request)
    key = f"chat:posted:{body.idempotency_key}"
    if stored := await rt.kv.get(key):
        reference = as_text(stored)
        return {
            "url": reference if reference.startswith("https://") else None,
            "external_id": reference,
        }
    bot = bot_for(rt, body.platform)
    try:
        chat = await bot.chat(body.connection_id)
        sent = await bot.send(body.connection_id, body.text, body.buttons)
    except BotUnavailable as exc:
        raise Problem(503, "channel-unavailable") from exc
    except BotApiError as exc:
        raise Problem(422, "channel-bot-not-admin", exc.description[:200]) from exc
    username = chat.get("username")
    reference = (
        f"{PUBLIC_HOSTS[body.platform]}/{username}/{sent[-1]}"
        if username
        else f"{body.connection_id}:{sent[-1]}"
    )
    await rt.kv.set(key, reference, ex=30 * 86_400)
    return {"url": reference if username else None, "external_id": reference}


class DeleteIn(BaseModel):
    platform: Literal["telegram", "bale"]
    connection_id: str = Field(min_length=1, max_length=64)
    url: str | None = Field(default=None, max_length=300)


@router.post("/channels/delete")
async def delete_from_channel(body: DeleteIn, request: Request, _: Sourcing) -> dict[str, Any]:
    rt = runtime_of(request)
    tail = (body.url or "").rsplit("/", 1)[-1].rsplit(":", 1)[-1]
    if not tail.isascii() or not tail.isdigit():
        raise Problem(422, "validation-error", "message reference is missing")
    bot = bot_for(rt, body.platform)
    try:
        await bot.delete(body.connection_id, int(tail))
    except BotUnavailable as exc:
        raise Problem(503, "channel-unavailable") from exc
    except BotApiError as exc:
        raise Problem(422, "validation-error", exc.description[:200]) from exc
    return {"deleted": True}
