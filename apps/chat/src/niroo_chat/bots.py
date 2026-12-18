import asyncio
import contextlib
from collections.abc import Awaitable, Callable
from typing import Any

import httpx

from niroo_chat.models import Contact, Document, Update, Voice
from niroo_chat.settings import Settings
from niroo_common.integrations.messengers import BotApiError, BotUnavailable, MessengerBot
from niroo_common.kv import KV
from niroo_common.telemetry import get_logger

log = get_logger("niroo.chat.bots")
PHOTO_TYPE = "image/jpeg"


def build(settings: Settings, http: httpx.AsyncClient) -> dict[str, MessengerBot]:
    bots: dict[str, MessengerBot] = {}
    if settings.telegram_token:
        bots["telegram"] = MessengerBot(
            "telegram", settings.telegram_token.get_secret_value(), http, settings.telegram_api_url
        )
    if settings.bale_token:
        bots["bale"] = MessengerBot(
            "bale", settings.bale_token.get_secret_value(), http, settings.bale_api_url
        )
    return bots


def _name(user: dict[str, Any]) -> str | None:
    full = " ".join(p for p in (user.get("first_name"), user.get("last_name")) if p).strip()
    return (full or str(user.get("username") or ""))[:120] or None


def to_update(platform: str, raw: dict[str, Any]) -> Update | None:
    update_id = str(raw.get("update_id", ""))
    if not update_id:
        return None
    callback = raw.get("callback_query")
    if callback:
        message = callback.get("message") or {}
        chat = message.get("chat") or {}
        sender = callback.get("from") or {}
        if chat.get("type", "private") != "private" or not callback.get("data"):
            return None
        return Update(
            update_id=update_id,
            platform=platform,
            chat_ref=str(chat.get("id") or sender.get("id")),
            user_ref=str(sender.get("id")) if sender.get("id") else None,
            user_name=_name(sender),
            callback=str(callback["data"])[:200],
            callback_id=str(callback.get("id")),
            language=sender.get("language_code"),
        )
    message = raw.get("message")
    if not message:
        return None
    chat = message.get("chat") or {}
    if chat.get("type", "private") != "private":
        return None
    sender = message.get("from") or {}
    update = Update(
        update_id=update_id,
        platform=platform,
        chat_ref=str(chat["id"]),
        user_ref=str(sender.get("id")) if sender.get("id") else None,
        user_name=_name(sender),
        text=str(message.get("text") or message.get("caption") or "")[:4000] or None,
        language=sender.get("language_code"),
    )
    sound = message.get("voice") or message.get("audio")
    if sound:
        update.voice = Voice(
            file_id=str(sound["file_id"]),
            duration=int(sound.get("duration") or 0),
            content_type=str(sound.get("mime_type") or "audio/ogg"),
        )
    document = message.get("document")
    if document:
        update.document = Document(
            file_id=str(document["file_id"]),
            name=str(document.get("file_name") or "file")[:120],
            content_type=str(document.get("mime_type") or "application/octet-stream"),
            size=int(document.get("file_size") or 0),
        )
    photos = message.get("photo") or []
    if photos and not document:
        largest = max(photos, key=lambda p: int(p.get("file_size") or 0))
        update.document = Document(
            file_id=str(largest["file_id"]),
            name="photo.jpg",
            content_type=PHOTO_TYPE,
            size=int(largest.get("file_size") or 0),
        )
    contact = message.get("contact")
    if contact and contact.get("phone_number"):
        update.contact = Contact(
            phone=str(contact["phone_number"])[:20],
            user_ref=str(contact.get("user_id")) if contact.get("user_id") else None,
        )
    return update


async def poll(
    platform: str,
    bot: MessengerBot,
    kv: KV,
    handle: Callable[[Update], Awaitable[None]],
    stop: asyncio.Event,
    timeout: int = 25,
) -> None:
    key = f"chat:offset:{platform}"
    with contextlib.suppress(BotApiError, BotUnavailable):
        await bot.delete_webhook()
    backoff = 1.0
    while not stop.is_set():
        stored = await kv.get(key)
        offset = int(stored) if stored else None
        try:
            batch = await bot.updates(offset, timeout=timeout)
        except BotUnavailable, BotApiError:
            log.warning("bots.poll_failed", platform=platform, backoff=backoff)
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(stop.wait(), backoff)
            backoff = min(backoff * 2, 60)
            continue
        backoff = 1.0
        for raw in batch:
            update = to_update(platform, raw)
            if update is not None:
                await handle(update)
            await kv.set(key, str(int(raw["update_id"]) + 1))


async def register_webhooks(settings: Settings, bots: dict[str, MessengerBot]) -> None:
    secret = settings.webhook_secret.get_secret_value()
    base = settings.chat_public_url.rstrip("/")
    for platform, bot in bots.items():
        try:
            await bot.set_webhook(f"{base}/webhooks/{platform}/{secret}", secret)
        except BotApiError, BotUnavailable:
            log.exception("bots.webhook_failed", platform=platform)


async def usernames(bots: dict[str, MessengerBot]) -> dict[str, str]:
    found: dict[str, str] = {}
    for platform, bot in bots.items():
        try:
            me = await bot.me()
        except BotApiError, BotUnavailable:
            log.warning("bots.identity_failed", platform=platform)
            continue
        if me.get("username"):
            found[platform] = str(me["username"])
    return found
