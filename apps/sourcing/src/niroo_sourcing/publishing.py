from typing import Any

from niroo_common.bus import Handler
from niroo_common.events import CloudEvent
from niroo_common.platform import PlatformError, PlatformUnavailable, seg
from niroo_common.telemetry import business_counter, get_logger
from niroo_sourcing.runtime import Runtime

TOPICS = ["niroo.job", "niroo.hire", "niroo-int.publication"]
log = get_logger("niroo.sourcing.publishing")
POSTED = business_counter("niroo_channel_posts_total", "Ads posted to business-owned channels")


async def internal(rt: Runtime, method: str, path: str, business: str, json: Any = None) -> Any:
    return await rt.api.call(
        method, f"/internal/v1{path}", json=json, headers={"X-Niroo-Business": business}
    )


def _core_org(pub: dict[str, Any], business: str) -> str:
    """The Resana company Core knows the business as (its own id until it is linked)."""
    return str(pub.get("core_org") or business)


HUB = "hub:"
APPLY = "Apply now"
FILLED = "This job is filled. Thank you to everyone who applied."
CLOSED_HERE = "Applications for this ad are closed here. Thank you to everyone who applied."


async def _chat_service(
    rt: Runtime, business: str, action: str, payload: dict[str, Any]
) -> dict[str, Any]:
    done: dict[str, Any] = await rt.chat.call(
        "POST",
        f"/internal/v1/channels/{seg(action)}",
        json=payload,
        headers={"X-Niroo-Business": business},
        timeout=20,
    )
    return done


async def legacy_post(rt: Runtime, business: str, pub: dict[str, Any]) -> dict[str, Any]:
    """The ad, on a channel connected before the hub: through Core's older connector on the
    stack, through Niroo's own bot otherwise. Answers ``url`` and, on the stack, Core's
    ``external_ref`` for the post."""
    provider = pub["channel"].removeprefix("own_")
    if rt.settings.resana:
        return await rt.platform.connector(
            provider,
            "post",
            {
                "connection_id": pub["connection_id"],
                "text": pub["text"],
                "url": pub.get("apply_url"),
                "button_label": APPLY,
            },
            org=_core_org(pub, business),
            key=f"pub:{pub['id']}:posted",
        )
    return await _chat_service(
        rt,
        business,
        "post",
        {
            "platform": provider,
            "connection_id": pub["connection_id"],
            "text": pub["text"],
            "buttons": [[{"text": APPLY, "url": pub["apply_url"]}]] if pub.get("apply_url") else [],
            "idempotency_key": pub["id"],
        },
    )


async def legacy_remove(rt: Runtime, business: str, pub: dict[str, Any]) -> bool:
    """Takes the post down; ``False`` when there is nothing to name it by."""
    provider = pub["channel"].removeprefix("own_")
    if rt.settings.resana:
        if not pub.get("external_ref"):
            return False
        await rt.platform.connector(
            provider,
            "remove",
            {"external_ref": pub["external_ref"]},
            org=_core_org(pub, business),
            key=f"pub:{pub['id']}:removed",
        )
        return True
    await _chat_service(
        rt,
        business,
        "delete",
        {"platform": provider, "connection_id": pub["connection_id"], "url": pub.get("url")},
    )
    return True


def _chat(pub: dict[str, Any]) -> dict[str, str]:
    handle = str(pub.get("handle") or "").strip().lstrip("@")
    return {"chat_id": f"@{handle}"} if handle else {}


def post_url(pub: dict[str, Any], message_id: str) -> str:
    handle = str(pub.get("handle") or "").strip().lstrip("@")
    site = {"own_telegram": "https://t.me", "own_bale": "https://ble.ir"}.get(pub["channel"])
    if handle and site and message_id.isdigit():
        return f"{site}/{handle}/{message_id}"
    return f"{HUB}{pub['channel'].removeprefix('own_')}:{message_id}"


def _message_id(url: str | None) -> str | None:
    last = (url or "").rstrip("/").rsplit("/", 1)[-1].rsplit(":", 1)[-1]
    return last if last.isdigit() else None


async def hub_post(rt: Runtime, business: str, pub: dict[str, Any]) -> dict[str, Any] | None:
    """The ad, from the business's own bot connected in Core's integrations hub."""
    arguments: dict[str, Any] = {"text": pub["text"], **_chat(pub)}
    if pub.get("apply_url"):
        arguments["buttons"] = [{"text": APPLY, "url": pub["apply_url"]}]
    return await rt.platform.integration_call(
        org=_core_org(pub, business),
        provider=pub["channel"].removeprefix("own_"),
        action="send_message",
        arguments=arguments,
        key=f"pub:{pub['id']}:posted",
    )


async def hub_close(
    rt: Runtime, business: str, pub: dict[str, Any], *, text: str = FILLED
) -> dict[str, Any] | None:
    """The bot answers under its own post that the job is filled (or, when the owner takes only
    this channel down, that the ad is closed there): bots on the hub cannot delete a post."""
    arguments: dict[str, Any] = {"text": text, **_chat(pub)}
    earlier = _message_id(pub.get("url"))
    if earlier:
        arguments["reply_to"] = earlier
    return await rt.platform.integration_call(
        org=_core_org(pub, business),
        provider=pub["channel"].removeprefix("own_"),
        action="send_message",
        arguments=arguments,
        key=f"pub:{pub['id']}:closed",
    )


async def publish(rt: Runtime, business: str, data: dict[str, Any]) -> int:
    posted = 0
    for channel in data.get("channels") or []:
        if channel.get("mode") != "own_channel" or not channel.get("publication_id"):
            continue
        pub = await internal(rt, "GET", f"/publications/{seg(channel['publication_id'])}", business)
        if pub["status"] in {"published", "removed"}:
            continue
        if str(pub.get("connection_id") or "").startswith(HUB) and rt.settings.resana:
            try:
                sent = await hub_post(rt, business, pub)
            except PlatformUnavailable:
                raise
            except PlatformError as exc:
                sent = None
                error = f"The channel didn't accept the post ({exc.status})."
            else:
                error = "The bot isn't connected in Resana's Integrations any more."
            if sent is None:
                await internal(
                    rt,
                    "PATCH",
                    f"/publications/{seg(pub['id'])}",
                    business,
                    {"status": "failed", "error": error},
                )
                continue
            await internal(
                rt,
                "PATCH",
                f"/publications/{seg(pub['id'])}",
                business,
                {"status": "published", "url": post_url(pub, str(sent.get("message_id") or ""))},
            )
            POSTED.inc()
            posted += 1
            continue
        if not pub.get("connection_id") or str(pub["connection_id"]).startswith(HUB):
            await internal(
                rt,
                "PATCH",
                f"/publications/{seg(pub['id'])}",
                business,
                {
                    "status": "failed",
                    "error": "The channel isn't connected; please reconnect it in Settings.",
                },
            )
            continue
        try:
            result = await legacy_post(rt, business, pub)
        except PlatformUnavailable:
            raise
        except PlatformError as exc:
            await internal(
                rt,
                "PATCH",
                f"/publications/{seg(pub['id'])}",
                business,
                {
                    "status": "failed",
                    "error": f"The channel didn't accept the post ({exc.status}).",
                },
            )
            continue
        done: dict[str, Any] = {
            "status": "published",
            "url": result.get("url") or result.get("external_id"),
        }
        if result.get("external_ref"):
            done["external_ref"] = str(result["external_ref"])
        await internal(rt, "PATCH", f"/publications/{seg(pub['id'])}", business, done)
        POSTED.inc()
        posted += 1
    return posted


def _route(rt: Runtime, pub: dict[str, Any]) -> str:
    """How a post in the business's own channel comes down: "hub" (the bot connected in Core
    answers under it), "core" (Core's connector for a channel connected before the hub),
    "bot" (Niroo's own bot deletes it), "none" when there is nothing to name it by, or
    "disconnected" when the channel it is in is not connected any more."""
    connection = str(pub.get("connection_id") or "")
    if rt.settings.resana:
        if connection.startswith(HUB):
            return "hub" if _message_id(pub.get("url")) else "none"
        if pub.get("external_ref"):
            return "core"
        return "disconnected" if not connection and pub.get("url") else "none"
    if not _message_id(pub.get("url")):
        return "none"
    return "bot" if connection else "disconnected"


async def _still_up(rt: Runtime, business: str, pub: dict[str, Any], error: str) -> str:
    await internal(
        rt,
        "PATCH",
        f"/publications/{seg(pub['id'])}",
        business,
        {"status": "removing", "error": error},
    )
    return "removing"


async def take_down(rt: Runtime, business: str, pub: dict[str, Any], *, text: str = FILLED) -> str:
    """Take one post in the business's own channel down and answer the publication's new
    status: "removed" once it is down (or when there is nothing to name it by), "removing" with
    the reason on the publication when it is still up, so the owner sees it and can retry."""
    route = _route(rt, pub)
    if route == "disconnected":
        return await _still_up(
            rt,
            business,
            pub,
            "The channel isn't connected any more; reconnect it in Settings, then remove the "
            "ad again.",
        )
    if route == "none":
        log.info("publishing.nothing_to_take_down", publication=pub["id"])
    else:
        try:
            if route == "hub":
                await hub_close(rt, business, pub, text=text)
            else:
                await legacy_remove(rt, business, pub)
        except PlatformUnavailable:
            raise
        except PlatformError as exc:
            log.warning("publishing.take_down_refused", publication=pub["id"], status=exc.status)
            return await _still_up(
                rt,
                business,
                pub,
                f"The channel didn't take the post down ({exc.status}). Remove it again to retry.",
            )
    await internal(rt, "PATCH", f"/publications/{seg(pub['id'])}", business, {"status": "removed"})
    return "removed"


async def close(rt: Runtime, business: str, hire_id: str) -> int:
    """The hire ended: every post in the business's own channels comes down."""
    removed = 0
    for pub in await internal(rt, "GET", f"/hires/{seg(hire_id)}/publications", business):
        if pub["mode"] != "own_channel" or pub["status"] not in ("published", "removing"):
            continue
        removed += await take_down(rt, business, pub) == "removed"
    return removed


async def withdraw(rt: Runtime, business: str, publication_id: str) -> str | None:
    """The owner took one channel down while the hire goes on: that post comes down."""
    try:
        pub = await internal(rt, "GET", f"/publications/{seg(publication_id)}", business)
    except PlatformError as exc:
        if exc.status == 404:
            return None
        raise
    if pub["mode"] != "own_channel" or pub["status"] != "removing":
        return None
    return await take_down(rt, business, pub, text=CLOSED_HERE)


async def companion_run(rt: Runtime, business: str) -> int:
    """On the stack, board ads are done by the browser the business paired in Core: the API
    hands them over (or closes them) now rather than at its next sweep."""
    if not rt.settings.resana:
        return 0
    done: dict[str, Any] = await internal(rt, "POST", "/companion/run", business)
    return int(done.get("moved", 0))


def handler(rt: Runtime) -> Handler:
    async def handle(event: CloudEvent) -> None:
        business = event.tenant_id or str(event.data.get("business_id", ""))
        if not business:
            return
        match event.type:
            case "niroo.job.published":
                await publish(rt, business, event.data)
                await companion_run(rt, business)
            case "niroo.hire.completed":
                await close(rt, business, str(event.data["hire_id"]))
                await companion_run(rt, business)
            case "niroo.int.publication.removed":
                if event.data.get("publication_id"):
                    await withdraw(rt, business, str(event.data["publication_id"]))
                await companion_run(rt, business)
            case _:
                return

    return handle
