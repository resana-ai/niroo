import uuid
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlencode

from niroo_chat import allowance, core
from niroo_chat.models import DeliveryIn
from niroo_chat.runtime import Runtime
from niroo_chat.store import Conversation
from niroo_common.integrations.messengers import BotApiError, BotUnavailable
from niroo_common.integrations.sms import SmsError
from niroo_common.integrations.speech import SpeechUnavailable, transcript
from niroo_common.platform import PlatformError, PlatformUnavailable
from niroo_common.telemetry import business_counter, get_logger

log = get_logger("niroo.chat.channels")
SENT = business_counter("niroo_chat_messages_sent_total", "Messages sent on messengers and SMS")
SENT_TTL = 86_400
SMS_KINDS = frozenset(
    {"invite", "reminder", "reject", "hired", "sms_link", "new_link", "interview_reminder"}
)
MINI_APP_PLATFORMS = frozenset({"telegram"})
Message = dict[str, Any]


def message(text: str, buttons: list[list[dict[str, str]]] | None = None, **extra: Any) -> Message:
    return {"text": text, "buttons": buttons or [], **extra}


async def to_platform(
    rt: Runtime,
    platform: str,
    chat_ref: str,
    out: Message,
    *,
    key: str,
    urgent: bool = False,
    answering: bool = False,
) -> bool:
    if rt.settings.resana and platform in core.PLATFORMS:
        return await _core_reply(rt, platform, chat_ref, out, key=key, answering=answering)
    if rt.settings.resana:
        return await _core_send(rt, platform, chat_ref, out, key=key, urgent=urgent)
    if await rt.kv.get(f"chat:sent:{key}"):
        return True
    if platform == "sms":
        return await to_sms(rt, chat_ref, str(out.get("text", "")), key=key)
    bot = rt.bots.get(platform)
    if bot is None:
        log.warning("channel.no_bot", platform=platform)
        return False
    try:
        await bot.send(chat_ref, str(out.get("text", "")), out.get("buttons") or [])
    except BotApiError as exc:
        log.warning("channel.send_rejected", platform=platform, status=exc.status)
        return False
    except BotUnavailable:
        log.warning("channel.send_unreachable", platform=platform)
        return False
    await rt.kv.set(f"chat:sent:{key}", "1", ex=SENT_TTL)
    SENT.inc()
    return True


async def _core_reply(
    rt: Runtime, platform: str, chat_ref: str, out: Message, *, key: str, answering: bool
) -> bool:
    try:
        await core.send(
            rt.platform,
            platform,
            chat_ref,
            str(out.get("text", "")),
            out.get("buttons") or [],
            key=key,
            answering=answering,
        )
    except (PlatformError, PlatformUnavailable) as exc:
        log.warning("channel.send_failed", platform=platform, error=type(exc).__name__)
        return False
    SENT.inc()
    return True


async def _core_send(
    rt: Runtime, platform: str, chat_ref: str, out: Message, *, key: str, urgent: bool
) -> bool:
    try:
        await rt.platform.send_message(
            channel=platform,
            to=chat_ref,
            text=str(out.get("text", "")),
            buttons=out.get("buttons") or [],
            priority="high" if urgent else "normal",
            key=key,
        )
    except (PlatformError, PlatformUnavailable) as exc:
        log.warning("channel.send_failed", platform=platform, error=type(exc).__name__)
        return False
    return True


async def to_sms(rt: Runtime, phone: str, text: str, *, key: str) -> bool:
    if rt.settings.resana:
        return await _core_send(rt, "sms", phone, message(text), key=key, urgent=True)
    if rt.sms is None:
        log.warning("sms.not_configured")
        return False
    if await rt.kv.get(f"chat:sent:{key}"):
        return True
    try:
        await rt.sms.send(phone, text)
    except SmsError as exc:
        log.warning("sms.failed", error=str(exc))
        return False
    await rt.kv.set(f"chat:sent:{key}", "1", ex=SENT_TTL)
    SENT.inc()
    return True


async def send_code(rt: Runtime, phone: str, code: str, text: str) -> bool:
    if rt.sms is None:
        return False
    try:
        await rt.sms.send_code(phone, code, text)
    except SmsError as exc:
        log.warning("sms.code_failed", error=str(exc))
        return False
    SENT.inc()
    return True


async def fetch_file(
    rt: Runtime, platform: str, file_id: str, *, update_id: str, org_id: str | None
) -> bytes:
    if rt.settings.resana:
        if not org_id:
            raise PlatformUnavailable("the business is not linked to a Resana company")
        return await core.fetch_file(
            rt.platform, platform, file_id, update_id=update_id, org_id=org_id
        )
    bot = rt.bots.get(platform)
    if bot is None:
        raise PlatformUnavailable(f"no {platform} bot")
    try:
        return await bot.download(file_id, rt.settings.max_file_bytes)
    except BotApiError as exc:
        raise PlatformError(exc.status, exc.description) from exc
    except BotUnavailable as exc:
        raise PlatformUnavailable(str(exc)) from exc


async def hear(
    rt: Runtime,
    platform: str,
    file_id: str,
    content_type: str,
    *,
    update_id: str,
    org_id: str | None,
) -> str | None:
    try:
        audio = await fetch_file(rt, platform, file_id, update_id=update_id, org_id=org_id)
        if rt.settings.resana:
            result = await rt.platform.transcribe(
                audio=audio, filename="voice.ogg", content_type=content_type
            )
            return transcript(result)
        if rt.speech is None:
            log.warning("speech.not_configured")
            return None
        return await rt.speech.transcribe(
            audio,
            filename="voice.ogg",
            content_type=content_type,
            hint="Niroo, hiring, barista, café",
        )
    except (PlatformError, PlatformUnavailable, SpeechUnavailable, ValueError) as exc:
        log.warning("chat.asr_unavailable", error=type(exc).__name__)
        return None


async def to_stream(rt: Runtime, conversation: str, out: Message, *, author: str = "niroo") -> str:
    entry = {
        "from": author,
        "text": out.get("text", ""),
        "buttons": out.get("buttons") or [],
        "kind": out.get("kind", "reply"),
        "at": datetime.now(UTC).isoformat(),
    }
    return await rt.streams.append(conversation, entry)


async def reply(rt: Runtime, conv: Conversation, outs: list[Message], *, turn_key: str) -> None:
    for index, out in enumerate(outs):
        if conv.channel in {"bale", "telegram"} and conv.chat_ref:
            await to_platform(
                rt, conv.channel, conv.chat_ref, out, key=f"{turn_key}:{index}", answering=True
            )
        await to_stream(rt, conv.conversation, out)


async def deliver(rt: Runtime, item: DeliveryIn) -> dict[str, Any]:
    out = message(item.text, item.buttons, kind=item.kind)
    if item.recipient == "candidate":
        return await _candidate(rt, item, out)
    return await _owner(rt, item, out)


async def _candidate_sms(rt: Runtime, item: DeliveryIn, phone: str, out: Message, key: str) -> bool:
    candidate = str(item.target.get("candidate_id") or "")
    status, receipt = await allowance.hold(
        rt, item.business_id, candidate, "sms", item.message_id, 1
    )
    if receipt is None:
        return status == "used"
    sent = await to_sms(rt, phone, _sms_text(rt, out), key=key)
    await allowance.finish(rt, item.business_id, receipt, used=sent)
    return sent


async def _candidate(rt: Runtime, item: DeliveryIn, out: Message) -> dict[str, Any]:
    target = item.target
    channel = str(target.get("channel") or "web")
    conversation = str(target.get("conversation") or f"cand:{target.get('candidate_id', '')}")
    phone = target.get("phone")
    key = f"out:{item.message_id}"
    sent_on: str | None = None
    if channel in {"bale", "telegram"} and target.get("chat_ref"):
        chat_ref = str(target["chat_ref"]).split(":", 1)[-1]
        if await to_platform(rt, channel, chat_ref, out, key=key, urgent=item.urgent):
            sent_on = channel
    elif channel == "sms" and phone:
        if await _candidate_sms(rt, item, str(phone), out, key):
            sent_on = "sms"
    await to_stream(rt, conversation, out)
    if sent_on is None and channel in {"web", "manual", "self"}:
        sent_on = "web"
    if (
        phone
        and item.kind in SMS_KINDS
        and channel != "sms"
        and await _candidate_sms(rt, item, str(phone), out, f"{key}:sms")
    ):
        sent_on = sent_on or "sms"
    if sent_on is None:
        return {"status": "failed", "channel": channel, "error": "channel unreachable"}
    return {"status": "sent", "channel": sent_on}


def mini_app(web_url: str, platform: str, out: Message) -> Message:
    base = web_url.rstrip("/")
    if platform not in MINI_APP_PLATFORMS or not base.startswith("https://"):
        return out
    rows = []
    for row in out.get("buttons") or []:
        line = []
        for button in row:
            url = str(button.get("url") or "")
            if url.startswith(f"{base}/"):
                target = url[len(base) :]
                line.append(
                    {"text": button["text"], "web_app": f"{base}/mini?{urlencode({'to': target})}"}
                )
            else:
                line.append(button)
        rows.append(line)
    return {**out, "buttons": rows}


async def _owner(rt: Runtime, item: DeliveryIn, out: Message) -> dict[str, Any]:
    sent_on: str | None = None
    for recipient in item.target.get("recipients") or []:
        user = recipient.get("user_id")
        if user:
            await to_stream(rt, f"own:{item.business_id}:{user}", out)
        for chat in recipient.get("chats") or []:
            ok = await to_platform(
                rt,
                str(chat["platform"]),
                str(chat["chat_ref"]),
                out
                if rt.settings.resana
                else mini_app(rt.settings.web_url, str(chat["platform"]), out),
                key=f"out:{item.message_id}:{chat['platform']}:{chat['chat_ref']}",
                urgent=item.urgent,
            )
            if ok and sent_on is None:
                sent_on = str(chat["platform"])
    return {"status": "sent", "channel": sent_on or "web"}


def _sms_text(rt: Runtime, out: Message) -> str:
    text = str(out.get("text", ""))
    links = [b["url"] for row in out.get("buttons") or [] for b in row if b.get("url")]
    if links:
        text += "\n" + links[0]
    return text[:600]


def turn_key() -> str:
    return uuid.uuid4().hex
