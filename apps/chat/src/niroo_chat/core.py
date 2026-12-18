import asyncio
import hashlib
import hmac
import json
from typing import Any

from pydantic import ValidationError

from niroo_chat import bots
from niroo_chat.models import Update
from niroo_common.integrations.messengers import chunks
from niroo_common.platform import PlatformClient, PlatformError, PlatformUnavailable, seg
from niroo_common.problems import Problem
from niroo_common.security import HOOK_TOKEN_TYPE, TokenVerifier
from niroo_common.telemetry import get_logger

log = get_logger("niroo.chat.core")
PRODUCT = "niroo"
PLATFORMS = ("bale", "telegram")
SIGNER = ("resana-core", "messenger_update", "messenger.update")
TOO_EARLY = ("update_not_found", "callback_not_found", "chat_not_reached")
REPLY_WAITS = (0.3, 0.7, 1.5, 3.0, 6.0, 12.0)
PRESS_WAITS = (0.3, 0.7, 1.5)


def connection_of(platform: str) -> str:
    return f"bot:{PRODUCT}:{platform}"


def _refuse(reason: str) -> Problem:
    log.warning("hook.refused", reason=reason)
    return Problem(401, "unauthenticated", "bad hook signature")


async def verify(verifier: TokenVerifier, authorization: str | None, body: bytes) -> dict[str, Any]:
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise _refuse("missing")
    claims = await verifier.verify(token, audience=PRODUCT, typ=HOOK_TOKEN_TYPE)
    if (claims.get("sub"), claims.get("token_type"), claims.get("purpose")) != SIGNER:
        raise _refuse("claims")
    digest = hashlib.sha256(body).hexdigest()
    if not hmac.compare_digest(str(claims.get("body_sha256", "")).encode(), digest.encode()):
        raise _refuse("body_sha256")
    try:
        delivery = json.loads(body)
    except ValueError:
        raise _refuse("json") from None
    if not isinstance(delivery, dict):
        raise _refuse("json")
    same = {"id": "delivery_id", "type": "type"}
    if delivery.get("type") == "update":
        same |= {"connection_id": "connection_id", "update_id": "update_id"}
    if any(delivery.get(f) is None or delivery[f] != claims.get(c) for f, c in same.items()):
        raise _refuse("mismatch")
    if delivery.get("org_id") != claims.get("org_id"):
        raise _refuse("mismatch")
    return delivery


def update_of(delivery: dict[str, Any]) -> Update | None:
    platform = str(delivery.get("provider"))
    if delivery["type"] != "update" or platform not in PLATFORMS:
        return None
    if delivery["connection_id"] != connection_of(platform):
        return None
    try:
        return bots.to_update(platform, delivery["update"])
    except (KeyError, TypeError, AttributeError, ValueError, ValidationError) as exc:
        log.warning("hook.unreadable_update", error=type(exc).__name__)
        return None


def core_buttons(buttons: list[list[dict[str, str]]]) -> list[list[dict[str, str]]]:
    rows = [
        [
            {"text": b["text"], "url": b["url"]}
            if b.get("url")
            else {"text": b["text"], "callback_data": b["data"]}
            for b in row
            if b.get("url") or b.get("data")
        ]
        for row in buttons
    ]
    return [row for row in rows if row]


def _too_early(exc: PlatformError) -> bool:
    body = exc.body if isinstance(exc.body, dict) else {}
    return exc.status in {403, 404} and str(body.get("type", "")).endswith(TOO_EARLY)


async def _post(
    platform: PlatformClient, path: str, body: dict[str, Any], *, key: str, waits: tuple[float, ...]
) -> None:
    for wait in (*waits, None):
        try:
            await platform.call("POST", path, json=body, headers={"Idempotency-Key": key})
        except PlatformError as exc:
            if wait is None or not (_too_early(exc) or exc.status >= 500):
                raise
        except PlatformUnavailable:
            if wait is None:
                raise
        else:
            return
        await asyncio.sleep(wait or 0)


async def send(
    platform: PlatformClient,
    channel: str,
    chat_ref: str,
    text: str,
    buttons: list[list[dict[str, str]]],
    *,
    key: str,
    answering: bool = False,
) -> None:
    path = f"/connectors/{seg(connection_of(channel))}/replies"
    parts = chunks(text)
    rows = core_buttons(buttons)
    for index, part in enumerate(parts):
        body: dict[str, Any] = {"chat_id": chat_ref, "text": part}
        if rows and index == len(parts) - 1:
            body["buttons"] = rows
        await _post(
            platform,
            path,
            body,
            key=f"{key}:{index}" if index else key,
            waits=REPLY_WAITS if answering else (),
        )


async def answer_press(platform: PlatformClient, channel: str, callback_id: str) -> None:
    await _post(
        platform,
        f"/connectors/{seg(connection_of(channel))}/callback-answers",
        {"callback_query_id": callback_id},
        key=f"press:{channel}:{callback_id}",
        waits=PRESS_WAITS,
    )


async def fetch_file(
    platform: PlatformClient, channel: str, file_id: str, *, update_id: str, org_id: str
) -> bytes:
    stored: dict[str, Any] = await platform.call(
        "POST",
        f"/connectors/{seg(connection_of(channel))}/files",
        json={"update_id": int(update_id), "file_id": file_id, "org_id": org_id},
        headers={"X-Resana-Org": org_id, "Idempotency-Key": f"chat-file:{channel}:{update_id}"},
        timeout=60,
    )
    return await platform.file_content(str(stored["file_id"]))
