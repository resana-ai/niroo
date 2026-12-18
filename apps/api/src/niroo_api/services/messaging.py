from typing import Any

from sqlalchemy import select

from niroo_api.models import Candidate, HireProject, MessageTemplate, OutboundMessage
from niroo_api.services.context import Ctx
from niroo_common.ids import new_id
from niroo_domain import messages
from niroo_domain.intake import HireNeeds

Buttons = list[list[dict[str, str]]]


async def template_body(ctx: Ctx, kind: str) -> str | None:
    row = await ctx.session.scalar(
        select(MessageTemplate).where(
            MessageTemplate.business_id == ctx.tenant, MessageTemplate.kind == kind
        )
    )
    return row.body if row else None


async def render(
    ctx: Ctx, kind: str, candidate: Candidate | None, hire: HireProject | None, **extra: str
) -> str:
    body = await template_body(ctx, kind)
    needs = HireNeeds.from_dict(hire.needs) if hire else HireNeeds()
    values = {
        "name": (candidate.full_name.split()[0] if candidate and candidate.full_name else "friend"),
        "business": ctx.biz.name,
        "role": hire.role_title if hire else needs.role_title or "",
        **extra,
    }
    return messages.render(kind, tone=ctx.biz.tone, body=body, **values)


async def to_candidate(
    ctx: Ctx,
    candidate: Candidate,
    *,
    kind: str,
    text: str,
    buttons: Buttons | None = None,
    urgent: bool = False,
    sms_fallback: bool = False,
) -> OutboundMessage | None:
    if (
        candidate.unsubscribed
        and not urgent
        and kind not in {"reject", "hired", "invite", "reminder"}
    ):
        return None
    message = OutboundMessage(
        id=new_id("out"),
        tenant_id=ctx.tenant,
        hire_id=candidate.hire_id,
        recipient="candidate",
        candidate_id=candidate.id,
        kind=kind,
        text=text,
        buttons=buttons or [],
        urgent=urgent,
        sms_fallback=sms_fallback,
        channel=candidate.channel,
    )
    ctx.session.add(message)
    await ctx.session.flush()
    ctx.emit(
        "niroo.int.outbound.queued",
        message.id,
        {"message_id": message.id, "recipient": "candidate", "urgent": urgent},
        key=candidate.id,
    )
    return message


async def to_owner(
    ctx: Ctx,
    *,
    kind: str,
    text: str,
    hire_id: str | None = None,
    buttons: Buttons | None = None,
    urgent: bool = False,
    extra: dict[str, Any] | None = None,
) -> OutboundMessage:
    message = OutboundMessage(
        id=new_id("out"),
        tenant_id=ctx.tenant,
        hire_id=hire_id,
        recipient="owner",
        kind=kind,
        text=text,
        buttons=buttons or [],
        urgent=urgent,
    )
    ctx.session.add(message)
    await ctx.session.flush()
    ctx.emit(
        "niroo.int.outbound.queued",
        message.id,
        {"message_id": message.id, "recipient": "owner", "urgent": urgent, **(extra or {})},
        key=ctx.tenant,
    )
    return message
