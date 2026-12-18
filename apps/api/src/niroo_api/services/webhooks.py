import asyncio
import hashlib
import hmac
import ipaddress
import json
from datetime import timedelta
from typing import Any
from urllib.parse import urlsplit

import httpx
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from niroo_api import schemas
from niroo_api.models import WebhookDelivery, WebhookEvent, WebhookSubscription
from niroo_api.services import messaging
from niroo_api.services.context import Ctx, get_or_404
from niroo_common import contracts, signing
from niroo_common.ids import new_id
from niroo_common.problems import Problem
from niroo_common.telemetry import business_counter, get_logger

log = get_logger("niroo.api.webhooks")
DELIVERIES = business_counter(
    "niroo_webhook_deliveries_total", "Webhook delivery attempts by outcome", ("outcome",)
)
RETRY_WINDOW = timedelta(hours=24)
FIRST_RETRY = timedelta(seconds=30)
LONGEST_WAIT = timedelta(hours=2)
BATCH = 20
LIMIT = 5
EVENTS = tuple(sorted(contracts.PUBLIC))


def secret(ctx: Ctx, subscription_id: str) -> str:
    key = ctx.rt.settings.link_secret.get_secret_value().encode()
    digest = hmac.new(key, f"webhook:{subscription_id}".encode(), hashlib.sha256).hexdigest()
    return f"whsec_{digest[:48]}"


def _blocked(address: str) -> bool:
    ip = ipaddress.ip_address(address)
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


async def check_target(ctx: Ctx, url: str) -> None:
    allow_private = ctx.rt.settings.webhooks_allow_private
    parts = urlsplit(url)
    if parts.scheme != "https" and not (allow_private and parts.scheme == "http"):
        raise Problem(422, "validation-error", "Webhook addresses must use https", field="url")
    if not parts.hostname or parts.username or parts.password:
        raise Problem(422, "validation-error", "That webhook address isn't valid", field="url")
    try:
        infos = await asyncio.get_running_loop().getaddrinfo(
            parts.hostname, parts.port or (443 if parts.scheme == "https" else 80)
        )
    except OSError as exc:
        raise Problem(
            422, "validation-error", "We couldn't find that webhook address", field="url"
        ) from exc
    if not allow_private and any(_blocked(str(info[4][0])) for info in infos):
        raise Problem(
            422,
            "validation-error",
            "Webhook addresses must be reachable on the public internet",
            field="url",
        )


def _out(sub: WebhookSubscription) -> schemas.WebhookOut:
    return schemas.WebhookOut.model_validate(sub)


async def listing(ctx: Ctx) -> list[schemas.WebhookOut]:
    ctx.require_owner()
    rows = (
        await ctx.session.scalars(
            select(WebhookSubscription)
            .where(WebhookSubscription.business_id == ctx.tenant)
            .order_by(WebhookSubscription.created_at)
        )
    ).all()
    return [_out(r) for r in rows]


async def create(ctx: Ctx, body: schemas.WebhookCreate) -> schemas.WebhookCreated:
    ctx.require_owner()
    if ctx.biz.current_plan(ctx.now) != "plus":
        raise Problem(
            402,
            "project-credit-required",
            "Webhooks come with the “Niroo Plus” plan.",
            product="plus",
        )
    count = await ctx.session.scalar(
        select(func.count())
        .select_from(WebhookSubscription)
        .where(WebhookSubscription.business_id == ctx.tenant)
    )
    if int(count or 0) >= LIMIT:
        raise Problem(409, "invalid-state-transition", f"You can have up to {LIMIT} webhooks")
    await check_target(ctx, body.url)
    sub = WebhookSubscription(
        id=new_id("whk"),
        tenant_id=ctx.tenant,
        business_id=ctx.tenant,
        url=body.url,
        description=body.description,
        events=sorted(set(body.events or EVENTS)),
        status="active",
        created_by=ctx.actor.id,
        failures=0,
    )
    ctx.session.add(sub)
    await ctx.session.flush()
    await ctx.log("webhook_added", f"Webhook added for {urlsplit(body.url).hostname}")
    return schemas.WebhookCreated(webhook=_out(sub), secret=secret(ctx, sub.id))


async def load(ctx: Ctx, webhook_id: str) -> WebhookSubscription:
    ctx.require_owner()
    return await get_or_404(ctx.session, WebhookSubscription, webhook_id, label="webhook")


async def remove(ctx: Ctx, sub: WebhookSubscription) -> None:
    await ctx.session.delete(sub)
    await ctx.log("webhook_removed", f"Webhook removed for {urlsplit(sub.url).hostname}")


async def send(
    ctx: Ctx, sub: WebhookSubscription, envelope: dict[str, Any]
) -> tuple[int | None, str | None]:
    try:
        await check_target(ctx, sub.url)
    except Problem as exc:
        return None, str(exc.detail or "blocked address")[:300]
    body = json.dumps(envelope, ensure_ascii=False, separators=(",", ":")).encode()
    headers = {
        "Content-Type": "application/json",
        "User-Agent": "Niroo-Webhooks/1.0",
        "Resana-Event-Id": str(envelope["id"]),
        "Resana-Event-Type": str(envelope["type"]),
        "Resana-Signature": signing.sign(body, secret(ctx, sub.id)),
    }
    try:
        response = await ctx.rt.http.post(
            sub.url,
            content=body,
            headers=headers,
            timeout=ctx.rt.settings.webhook_timeout_seconds,
            follow_redirects=False,
        )
    except httpx.HTTPError as exc:
        DELIVERIES.labels("error").inc()
        return None, type(exc).__name__
    if 200 <= response.status_code < 300:
        DELIVERIES.labels("delivered").inc()
        return response.status_code, None
    DELIVERIES.labels("rejected").inc()
    return response.status_code, f"HTTP {response.status_code}"


async def test(ctx: Ctx, sub: WebhookSubscription) -> schemas.WebhookTestOut:
    envelope = {
        "id": new_id("evt"),
        "type": contracts.WEBHOOK_TEST,
        "time": ctx.now.isoformat().replace("+00:00", "Z"),
        "business_id": ctx.tenant,
        "data": {"webhook_id": sub.id},
    }
    status, error = await send(ctx, sub, envelope)
    return schemas.WebhookTestOut(
        event_id=str(envelope["id"]), delivered=error is None, status=status, error=error
    )


def _backoff(attempts: int) -> timedelta:
    wait: timedelta = FIRST_RETRY * 2 ** max(attempts - 1, 0)
    return min(wait, LONGEST_WAIT)


async def fan_out(ctx: Ctx) -> int:
    events = (
        await ctx.session.scalars(
            select(WebhookEvent)
            .where(WebhookEvent.tenant_id == ctx.tenant, WebhookEvent.fanned_out.is_(False))
            .order_by(WebhookEvent.created_at)
            .limit(200)
        )
    ).all()
    if not events:
        return 0
    subs = (
        await ctx.session.scalars(
            select(WebhookSubscription).where(
                WebhookSubscription.business_id == ctx.tenant,
                WebhookSubscription.status == "active",
            )
        )
    ).all()
    created = 0
    for event in events:
        for sub in subs:
            if event.type not in sub.events or sub.created_at > event.created_at:
                continue
            result = await ctx.session.execute(
                insert(WebhookDelivery)
                .values(
                    id=new_id("whd"),
                    tenant_id=ctx.tenant,
                    subscription_id=sub.id,
                    event_id=event.id,
                    event_type=event.type,
                    status="pending",
                    attempts=0,
                    next_attempt_at=ctx.now,
                )
                .on_conflict_do_nothing()
                .returning(WebhookDelivery.id)
            )
            created += 1 if result.scalar() is not None else 0
        event.fanned_out = True
    return created


async def deliver_due(ctx: Ctx) -> int:
    rows = (
        await ctx.session.execute(
            select(WebhookDelivery, WebhookSubscription, WebhookEvent)
            .join(WebhookSubscription, WebhookSubscription.id == WebhookDelivery.subscription_id)
            .join(WebhookEvent, WebhookEvent.id == WebhookDelivery.event_id)
            .where(
                WebhookDelivery.tenant_id == ctx.tenant,
                WebhookDelivery.status == "pending",
                WebhookDelivery.next_attempt_at <= ctx.now,
            )
            .order_by(WebhookDelivery.next_attempt_at)
            .limit(BATCH)
        )
    ).all()
    delivered = 0
    for delivery, sub, event in rows:
        delivery.attempts += 1
        status, error = await send(ctx, sub, event.payload)
        delivery.last_status = status
        delivery.last_error = error
        if error is None:
            delivery.status = "delivered"
            delivery.delivered_at = ctx.now
            sub.failures = 0
            sub.last_delivery_at = ctx.now
            delivered += 1
            continue
        sub.failures += 1
        if ctx.now - delivery.created_at >= RETRY_WINDOW:
            delivery.status = "failed"
            log.warning("webhook.gave_up", webhook_id=sub.id, event_type=delivery.event_type)
            await messaging.to_owner(
                ctx,
                kind="webhook_failed",
                text=(
                    f"Your webhook at {urlsplit(sub.url).hostname} has not accepted a "
                    f"“{delivery.event_type}” event for 24 hours ({error}). "
                    "Check the address in Settings → Webhooks."
                ),
            )
        else:
            delivery.next_attempt_at = ctx.now + _backoff(delivery.attempts)
    return delivered


async def dispatch(ctx: Ctx) -> int:
    await fan_out(ctx)
    return await deliver_due(ctx)


async def deliveries(ctx: Ctx, sub: WebhookSubscription) -> list[schemas.WebhookDeliveryOut]:
    rows = (
        await ctx.session.scalars(
            select(WebhookDelivery)
            .where(WebhookDelivery.subscription_id == sub.id)
            .order_by(WebhookDelivery.created_at.desc())
            .limit(50)
        )
    ).all()
    return [schemas.WebhookDeliveryOut.model_validate(r) for r in rows]
