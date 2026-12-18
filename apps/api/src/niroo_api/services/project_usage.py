"""Private Niroo admission and completion records for metered candidate interactions."""

import hashlib
from datetime import timedelta
from typing import Literal

from sqlalchemy import func, or_, select

from niroo_api.models import Candidate, OutboundMessage, ProjectUsage
from niroo_api.services import hires
from niroo_api.services.context import Ctx, get_or_404
from niroo_common.ids import new_id
from niroo_common.problems import Problem
from niroo_domain import plans

Meter = Literal["sms", "asr_seconds"]


async def reserve(
    ctx: Ctx, *, candidate: Candidate, meter: Meter, reference: str, quantity: int
) -> dict[str, str]:
    ctx.require_writable()
    await ctx.lock_allowance()
    hire = await hires.load(ctx, candidate.hire_id)
    quota = plans.quota(await hires.credit_kind(ctx, hire))
    if meter == "sms":
        message = await get_or_404(ctx.session, OutboundMessage, reference, label="message")
        if (
            message.candidate_id != candidate.id
            or message.recipient != "candidate"
            or message.hire_id != hire.id
            or quantity != 1
            or not (message.sms_fallback or candidate.channel == "sms")
        ):
            raise Problem(
                409, "invalid-state-transition", "This message is not eligible for a text."
            )
        key = reference
        maximum = quota.sms
    else:
        key = f"{candidate.id}:{reference}"
        maximum = quota.asr_minutes * 60
    digest = hashlib.sha256(key.encode()).hexdigest()
    existing = await ctx.session.scalar(
        select(ProjectUsage).where(
            ProjectUsage.hire_id == hire.id,
            ProjectUsage.meter == meter,
            ProjectUsage.request_key == digest,
        )
    )
    if existing is not None:
        if existing.quantity != quantity:
            raise Problem(
                409,
                "invalid-state-transition",
                "This request was already recorded with another size.",
            )
        if existing.settled_at is not None:
            return {"status": "used"}
        if existing.held_until > ctx.now:
            return {"status": "held"}
        await ctx.session.delete(existing)
        await ctx.session.flush()
    if candidate.unsubscribed or (meter == "sms" and message.status != "queued"):
        return {"status": "unavailable"}
    used = await ctx.session.scalar(
        select(func.sum(ProjectUsage.quantity)).where(
            ProjectUsage.hire_id == hire.id,
            ProjectUsage.meter == meter,
            or_(ProjectUsage.settled_at.is_not(None), ProjectUsage.held_until > ctx.now),
        )
    )
    if int(used or 0) + quantity > maximum:
        return {"status": "exhausted"}
    usage = ProjectUsage(
        id=new_id("use"),
        tenant_id=ctx.tenant,
        hire_id=hire.id,
        meter=meter,
        request_key=digest,
        quantity=quantity,
        held_until=ctx.now + timedelta(minutes=5),
    )
    ctx.session.add(usage)
    await ctx.session.flush()
    return {"status": "reserved", "id": usage.id}


async def settle(ctx: Ctx, *, receipt_id: str, used: bool) -> dict[str, str]:
    await ctx.lock_allowance()
    receipt = await get_or_404(ctx.session, ProjectUsage, receipt_id, label="usage")
    if receipt.settled_at is not None:
        return {"status": "used"}
    if not used:
        await ctx.session.delete(receipt)
        return {"status": "released"}
    if receipt.held_until <= ctx.now:
        raise Problem(409, "invalid-state-transition", "This usage reservation expired.")
    quantity = receipt.quantity
    if receipt.meter == "asr_seconds":
        prior = int(
            await ctx.session.scalar(
                select(func.sum(ProjectUsage.quantity)).where(
                    ProjectUsage.hire_id == receipt.hire_id,
                    ProjectUsage.meter == receipt.meter,
                    ProjectUsage.settled_at.is_not(None),
                )
            )
            or 0
        )
        quantity = (prior + quantity + 59) // 60 - (prior + 59) // 60
    receipt.settled_at = ctx.now
    receipt.report_quantity = quantity
    if quantity == 0 or not ctx.rt.settings.resana:
        receipt.reported_at = ctx.now
    await ctx.bump(ctx.tenant, receipt.meter, receipt.quantity)
    return {"status": "used"}
