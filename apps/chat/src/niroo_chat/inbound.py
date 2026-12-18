import contextlib
from typing import Any

from niroo_chat import actions, allowance, channels, core
from niroo_chat.channels import Message, message
from niroo_chat.models import Update
from niroo_chat.runtime import Runtime
from niroo_chat.store import Conversation
from niroo_chat.upstream import problem_code
from niroo_common.integrations.messengers import BotApiError, BotUnavailable
from niroo_common.integrations.speech import SPEECH_TIMEOUT
from niroo_common.kv import as_text, first_time, hit_rate_limit, lock
from niroo_common.platform import PlatformError, PlatformUnavailable, seg
from niroo_common.telemetry import business_counter, get_logger

log = get_logger("niroo.chat.inbound")
INBOUND = business_counter("niroo_chat_updates_total", "Inbound bot updates processed")
WELCOME = (
    "Hi! I'm Niroo, a hiring assistant for small businesses. "
    "If you own a business, sign in on the web and connect your messenger account; "
    "if you're looking for a job, open the link in the job ad."
)
VOICE_LONG = "Voice messages can be up to 3 minutes; please send a few shorter ones."
VOICE_DOWN = "I can't listen to voice messages right now; please type instead."
RATE = "Messages are arriving very quickly; please wait a moment."
LOGIN = {
    "ask": "To sign in to Niroo, share your phone number with the button below.",
    "button": "📱 Share my number",
    "own": "Please share this account's own number with the button.",
    "done": "✅ You're signed in. Go back to your browser; you can also work with Niroo right here.",
    "expired": "This sign-in has expired; please start again from the sign-in page.",
}
FILE_TYPES = frozenset(
    {
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "image/jpeg",
        "image/png",
        "image/webp",
    }
)


async def acknowledge(rt: Runtime, update: Update) -> None:
    if not update.callback_id:
        return
    if rt.settings.resana:
        try:
            await core.answer_press(rt.platform, update.platform, update.callback_id)
        except (PlatformError, PlatformUnavailable) as exc:
            log.warning("chat.press_not_answered", error=type(exc).__name__)
        return
    bot = rt.bots.get(update.platform)
    if bot is None:
        return
    with contextlib.suppress(BotApiError, BotUnavailable):
        await bot.answer_callback(update.callback_id)


async def process(rt: Runtime, update: Update) -> None:
    if not await first_time(rt.kv, f"chat:upd:{update.platform}:{update.update_id}"):
        return
    await acknowledge(rt, update)
    limited, _, _ = await hit_rate_limit(
        rt.kv, f"chat:{update.platform}:{update.chat_ref}", rt.settings.rate_limit_per_minute
    )
    if limited:
        if await first_time(rt.kv, f"chat:rl-note:{update.platform}:{update.chat_ref}", ttl=60):
            await channels.to_platform(
                rt,
                update.platform,
                update.chat_ref,
                message(RATE),
                key=f"rl:{update.platform}:{update.update_id}",
                answering=True,
            )
        return
    # Voice processing can outlive a normal turn on CPU. A second update must not
    # run against stale context while an earlier recording is still being read.
    ttl = int(rt.settings.agent_turn_timeout_seconds) + 60
    if update.voice is not None:
        ttl += SPEECH_TIMEOUT
    async with lock(
        rt.kv, f"chat:{update.platform}:{update.chat_ref}", ttl=ttl, wait=30
    ) as acquired:
        if not acquired:
            await channels.to_platform(
                rt,
                update.platform,
                update.chat_ref,
                message(
                    "Still handling the previous message. Please send this one again after my reply."
                ),
                key=f"busy:{update.platform}:{update.update_id}",
                answering=True,
            )
            return
        conv, outs = await route(rt, update)
        INBOUND.inc()
        turn_key = f"{update.platform}:{update.update_id}"
        if conv is None:
            for index, out in enumerate(outs):
                await channels.to_platform(
                    rt,
                    update.platform,
                    update.chat_ref,
                    out,
                    key=f"{turn_key}:{index}",
                    answering=True,
                )
            return
        await rt.store.save(conv)
        await channels.reply(rt, conv, outs, turn_key=turn_key)


async def route(rt: Runtime, update: Update) -> tuple[Conversation | None, list[Message]]:
    text = (update.text or "").strip()
    if text.startswith("/start"):
        payload = text.split(maxsplit=1)[1].strip() if " " in text else ""
        if payload.startswith("login_"):
            return await begin_login(rt, update, payload.removeprefix("login_"))
        if payload.startswith("link_"):
            return await link_owner(rt, update, payload.removeprefix("link_"))
        if payload.startswith("j_"):
            return await start_candidate(rt, update, payload.removeprefix("j_"))
    if update.contact is not None and (
        nonce := await rt.kv.get(f"chat:login:{update.platform}:{update.chat_ref}")
    ):
        return await finish_login(rt, update, as_text(nonce))
    conv = await rt.store.by_chat(update.platform, update.chat_ref) or await discover_owner(
        rt, update
    )
    if conv is None:
        return None, [
            message(
                WELCOME,
                [[{"text": "Business owner sign-in", "url": f"{rt.settings.web_url}/start"}]],
            )
        ]
    from_voice = False
    if update.voice is not None:
        if update.voice.duration > rt.settings.max_voice_seconds:
            return conv, [message(VOICE_LONG)]
        receipt = None
        if conv.party == "candidate":
            availability, receipt = await allowance.hold(
                rt,
                conv.business_id,
                conv.candidate_id or "",
                "asr_seconds",
                f"{update.platform}:{update.update_id}",
                update.voice.duration,
            )
            if receipt is None:
                if availability == "exhausted":
                    if (update.language or "").startswith("fa"):
                        return conv, [
                            message(
                                "زمان تبدیل صدا به متن این فرصت به پایان رسیده است. لطفاً پاسخ را بنویسید."
                            )
                        ]
                    return conv, [
                        message(
                            "This project has used its voice allowance. Please type your answer instead."
                        )
                    ]
                return conv, [message(VOICE_DOWN)]
        heard = await channels.hear(
            rt,
            update.platform,
            update.voice.file_id,
            update.voice.content_type,
            update_id=update.update_id,
            org_id=conv.resana_org,
        )
        if receipt is not None:
            await allowance.finish(rt, conv.business_id, receipt, used=bool(heard))
        if not heard:
            return conv, [message(VOICE_DOWN)]
        text, from_voice = heard, True
        await channels.to_stream(rt, conv.conversation, message(f"🎤 {heard}"), author="user")
    elif update.contact is not None and update.contact.user_ref == update.user_ref:
        text = update.contact.phone
        await channels.to_stream(rt, conv.conversation, message(f"📱 {text}"), author="user")
    elif text:
        await channels.to_stream(rt, conv.conversation, message(text), author="user")
    if update.document is not None:
        return conv, await attach(rt, conv, update)
    if update.callback:
        if actions.is_local(conv, update.callback):
            return conv, await actions.handle(rt, conv, update.callback)
        return conv, await agent_turn(
            rt, conv, turn_id=f"{update.platform}:{update.update_id}", action=update.callback
        )
    if conv.party == "owner" and conv.pending.get("reply_to") and text:
        return conv, await actions.owner_reply(rt, conv, text)
    return conv, await agent_turn(
        rt,
        conv,
        turn_id=f"{update.platform}:{update.update_id}",
        text=text,
        from_voice=from_voice,
    )


async def agent_turn(
    rt: Runtime,
    conv: Conversation,
    *,
    turn_id: str,
    text: str = "",
    action: str | None = None,
    from_voice: bool = False,
) -> list[Message]:
    body: dict[str, Any] = {
        "turn_id": turn_id,
        "party": conv.party,
        "channel": conv.channel,
        "conversation": conv.conversation,
        "business_id": conv.business_id,
        "user_id": conv.user_id,
        "user_name": conv.user_name,
        "candidate_id": conv.candidate_id,
        "text": text,
        "action": action,
        "from_voice": from_voice,
        "context": conv.context,
    }
    try:
        result = await rt.agent.call(
            "POST",
            "/internal/v1/turns",
            json=body,
            timeout=rt.settings.agent_turn_timeout_seconds,
        )
    except PlatformUnavailable:
        return [message(actions.UNAVAILABLE)]
    except PlatformError as exc:
        log.warning("chat.agent_error", status=exc.status)
        return [message("Something went wrong; please try again.")]
    conv.context = dict(result.get("context") or {})
    return [
        message(m.get("text", ""), m.get("buttons") or []) for m in result.get("messages") or []
    ]


async def begin_login(
    rt: Runtime, update: Update, nonce: str
) -> tuple[Conversation | None, list[Message]]:
    bot = rt.bots.get(update.platform)
    if bot is None:
        return None, [message(LOGIN["expired"])]
    await rt.kv.set(f"chat:login:{update.platform}:{update.chat_ref}", nonce, ex=900)
    try:
        await bot.ask_contact(update.chat_ref, LOGIN["ask"], LOGIN["button"])
    except (BotApiError, BotUnavailable) as exc:
        log.warning("chat.login_ask_failed", error=type(exc).__name__)
    return None, []


async def finish_login(
    rt: Runtime, update: Update, nonce: str
) -> tuple[Conversation | None, list[Message]]:
    contact = update.contact
    if contact is None or not contact.user_ref or contact.user_ref != update.user_ref:
        return None, [message(LOGIN["own"])]
    try:
        confirmed = await rt.identity.call(
            "POST",
            f"/internal/v1/messenger-logins/{seg(nonce)}",
            json={
                "phone": contact.phone if contact.phone.startswith("+") else f"+{contact.phone}",
                "platform": update.platform,
                "chat_ref": update.chat_ref,
                "name": update.user_name,
            },
        )
    except PlatformError as exc:
        log.info("chat.login_rejected", status=exc.status)
        await rt.kv.delete(f"chat:login:{update.platform}:{update.chat_ref}")
        return None, [message(LOGIN["expired"])]
    await rt.kv.delete(f"chat:login:{update.platform}:{update.chat_ref}")
    await rt.api.post(
        "/channel-links/direct",
        json={
            "user_id": confirmed["user_id"],
            "display_name": confirmed.get("name") or update.user_name or "",
            "platform": update.platform,
            "chat_ref": update.chat_ref,
        },
    )
    bot = rt.bots.get(update.platform)
    if bot is not None:
        with contextlib.suppress(BotApiError, BotUnavailable):
            await bot.clear_keyboard(update.chat_ref, LOGIN["done"])
            return None, []
    return None, [message(LOGIN["done"])]


async def link_owner(
    rt: Runtime, update: Update, token: str
) -> tuple[Conversation | None, list[Message]]:
    try:
        await rt.api.post(
            "/channel-links/claim",
            json={"token": token, "platform": update.platform, "chat_ref": update.chat_ref},
        )
    except PlatformError as exc:
        if exc.status in {404, 409, 410, 422}:
            return None, [
                message(
                    "This link has expired or was already used; please get a fresh one on the web."
                )
            ]
        raise
    conv = await discover_owner(rt, update)
    if conv is None:
        return None, [message("Your account is connected; now set up your business on the web.")]
    return conv, [
        message(
            "Your Resana account is connected ✅ You can hire right from here. "
            "Tell me who you need, for example “I need a barista for evening shifts”."
        )
    ]


async def discover_owner(rt: Runtime, update: Update) -> Conversation | None:
    try:
        found = await rt.api.get(
            "/channel-links", platform=update.platform, chat_ref=update.chat_ref
        )
    except PlatformError as exc:
        if exc.status == 404:
            return None
        raise
    businesses = [
        {
            "id": str(b["id"]),
            "name": str(b["name"]),
            "role": str(b["role"]),
            "org_id": str(b.get("org_id") or ""),
        }
        for b in found.get("businesses") or []
    ]
    user_id = str(found["user_id"])
    business_id = businesses[0]["id"] if businesses else ""
    conv = Conversation(
        conversation=f"own:{business_id}:{user_id}",
        party="owner",
        channel=update.platform,
        chat_ref=update.chat_ref,
        business_id=business_id,
        user_id=user_id,
        user_name=found.get("display_name"),
        businesses=businesses,
    )
    await rt.store.save(conv)
    return conv


async def start_candidate(
    rt: Runtime, update: Update, code: str
) -> tuple[Conversation | None, list[Message]]:
    try:
        started = await rt.api.post(
            "/candidates/start",
            json={
                "code": code,
                "channel": update.platform,
                "identity_ref": f"{update.platform}:{update.chat_ref}",
            },
        )
    except PlatformError as exc:
        if problem_code(exc) in {
            "NIROO_JOB_CLOSED",
            "NIROO_NOT_FOUND",
            "NIROO_HIRE_NOT_ACTIVE",
        } or exc.status in {402, 404, 409, 410}:
            return None, [
                message("This job is no longer taking new applicants. Thanks for your interest.")
            ]
        raise
    conv = Conversation(
        conversation=str(started["conversation"] or f"cand:{started['candidate_id']}"),
        party="candidate",
        channel=update.platform,
        chat_ref=update.chat_ref,
        business_id=str(started["business_id"]),
        candidate_id=str(started["candidate_id"]),
        org_id=started.get("org_id"),
        user_name=update.user_name,
    )
    await rt.store.save(conv)
    outs = await agent_turn(
        rt, conv, turn_id=f"{update.platform}:{update.update_id}", action="start"
    )
    return conv, outs


async def attach(rt: Runtime, conv: Conversation, update: Update) -> list[Message]:
    document = update.document
    if document is None or conv.party != "candidate":
        return [message("I got your file, but it isn't needed here.")]
    if document.size > rt.settings.max_file_bytes:
        return [message(f"Files can be up to {rt.settings.max_file_bytes // 1_048_576} MB.")]
    if document.content_type not in FILE_TYPES:
        return [
            message("I can only take a PDF, a DOCX or a photo. Niroo never asks for ID documents.")
        ]
    try:
        content = await channels.fetch_file(
            rt,
            update.platform,
            document.file_id,
            update_id=update.update_id,
            org_id=conv.resana_org,
        )
        await rt.api.post(
            f"/candidates/{seg(conv.candidate_id)}/files",
            business=conv.business_id,
            files={"file": (document.name, content, document.content_type)},
            timeout=45,
        )
    except PlatformUnavailable:
        return [message(actions.UNAVAILABLE)]
    except PlatformError:
        return [message("The file wasn't saved; please send it again.")]
    return [message("Got your CV ✅ I'll add it to your application for the employer.")]
