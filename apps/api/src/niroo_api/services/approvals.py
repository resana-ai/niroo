from collections.abc import Awaitable, Callable
from typing import Any

from sqlalchemy import select

from niroo_api import schemas
from niroo_api.db import tenant_session
from niroo_api.models import HireProject, PendingAction
from niroo_api.services import messaging
from niroo_api.services.context import Ctx
from niroo_common.ids import new_id
from niroo_common.platform import PlatformError, PlatformUnavailable
from niroo_common.problems import Problem
from niroo_common.telemetry import get_logger
from niroo_domain.autonomy import (
    ACTION_CLASS,
    POWER_FOR_ACTION,
    Action,
    MemberRole,
    Power,
    has_power,
)

log = get_logger("niroo.api.approvals")

Executor = Callable[[Ctx, PendingAction], Awaitable[None]]
Rejector = Callable[[Ctx, PendingAction], Awaitable[None]]
EXECUTORS: dict[str, Executor] = {}
AGENT_REQUEST = "agent_request"
REQUEST_DAYS = 7
REJECTORS: dict[str, Rejector] = {}
LABELS = {
    "publish": "Publish the ad",
    "first_contact_batch": "First message to applicants",
    "invite_batch": "Interview invitations",
    "message": "Send a message",
    "sms_link": "Text the chat link",
    "pool_invite": "Invite your talent pool",
    "answer_question": "Answer a candidate's question",
    "reject_batch": "Final rejections",
    "hire": "Record a hire",
}
CHANNEL_LABELS = {
    "resana": "Resana",
    "own_bale": "your Bale channel",
    "own_telegram": "your Telegram channel",
    "divar": "Divar",
    "boards": "job boards",
    "jobinja": "Jobinja",
    "e-estekhdam": "e-Estekhdam",
    "karboom": "Karboom",
    "jobvision": "JobVision",
    "irantalent": "IranTalent",
}
GUIDED_CHANNELS = frozenset({"divar", "boards"})


def channel_label(channel: str) -> str:
    return CHANNEL_LABELS.get(channel, channel)


def executor(action: str) -> Callable[[Executor], Executor]:
    def register(fn: Executor) -> Executor:
        EXECUTORS[action] = fn
        return fn

    return register


def rejector(action: str) -> Callable[[Rejector], Rejector]:
    def register(fn: Rejector) -> Rejector:
        REJECTORS[action] = fn
        return fn

    return register


def _action_class(action: str) -> str:
    try:
        return ACTION_CLASS[Action(action)].value
    except ValueError:
        return "outward"


async def open_action(
    ctx: Ctx,
    *,
    action: str,
    hire_id: str | None,
    summary: str,
    payload: dict[str, Any],
    supersede: bool = True,
    exclusive: bool = True,
) -> PendingAction:
    if supersede and hire_id:
        stale = (
            await ctx.session.scalars(
                select(PendingAction).where(
                    PendingAction.hire_id == hire_id,
                    PendingAction.action == action,
                    PendingAction.status == "pending",
                )
            )
        ).all()
        for row in stale:
            row.status = "expired"
    elif hire_id and exclusive:
        existing = await ctx.session.scalar(
            select(PendingAction).where(
                PendingAction.hire_id == hire_id,
                PendingAction.action == action,
                PendingAction.status == "pending",
            )
        )
        if existing is not None:
            raise Problem(409, "approval-pending", approval_id=existing.id)
    power = POWER_FOR_ACTION.get(action)
    pa = PendingAction(
        id=new_id("pa"),
        tenant_id=ctx.tenant,
        hire_id=hire_id,
        action=action,
        summary=summary,
        payload=payload,
        required_power=power.value if power else None,
        created_by=ctx.actor.kind,
        status="pending",
    )
    ctx.session.add(pa)
    await ctx.session.flush()
    if not ctx.rt.settings.resana:
        await ctx.log(
            "approval_requested",
            f"Approval card created: “{LABELS.get(action, action)}”",
            hire_id=hire_id,
            approval_ref=pa.id,
        )
        await _card(ctx, pa, hire_id)
        return pa
    try:
        approval = await ctx.rt.platform.create_approval(
            subject=hire_id or ctx.tenant,
            action=action,
            action_class=_action_class(action),
            summary=summary,
            payload={"pending_action_id": pa.id},
            tenant=ctx.biz.resana_org_id or ctx.tenant,
            key=pa.id,
        )
        approval_id = approval.get("id")
        pa.approval_request_id = str(approval_id) if approval_id else None
    except (PlatformError, PlatformUnavailable) as exc:
        log.warning("approval.core_unavailable", pending_action=pa.id, error=type(exc).__name__)
    await ctx.log(
        "approval_requested",
        f"Approval card created: “{LABELS.get(action, action)}”",
        hire_id=hire_id,
        approval_ref=pa.id,
    )
    await _card(ctx, pa, hire_id)
    return pa


async def _card(ctx: Ctx, pa: PendingAction, hire_id: str | None) -> None:
    await messaging.to_owner(
        ctx,
        kind="approval",
        text=card_text(pa),
        hire_id=hire_id,
        buttons=[
            [
                {"text": "Approve", "data": f"apr:{pa.id}:approve"},
                {"text": "Reject", "data": f"apr:{pa.id}:reject"},
            ],
            [{"text": "Edit on the web", "url": f"{ctx.rt.settings.web_url}/approvals#{pa.id}"}],
        ],
        extra={"pending_action_id": pa.id},
    )


def card_text(pa: PendingAction) -> str:
    lines = [f"🟠 {LABELS.get(pa.action, pa.action)}", pa.summary]
    payload = pa.payload
    if payload.get("title"):
        lines.append(f"Title: {payload['title']}")
    if payload.get("preview"):
        lines.append(str(payload["preview"])[:600])
    if payload.get("salary") and str(payload["salary"]) not in str(payload.get("preview", "")):
        lines.append(f"Pay: {payload['salary']}")
    if payload.get("channels"):
        modes = payload.get("modes") or {}
        lines.append(
            "Channels: "
            + ", ".join(
                f"{channel_label(c)} (guided)"
                if modes.get(c, "guided_manual" if c in GUIDED_CHANNELS else "") == "guided_manual"
                else channel_label(c)
                for c in payload["channels"]
            )
        )
    if payload.get("questions"):
        lines.append("Screening questions:")
        lines.extend(f"• {q}" for q in payload["questions"])
    if payload.get("count"):
        lines.append(f"Count: {payload['count']}")
    return "\n".join(lines)


def can_decide(role: MemberRole, powers: list[str], pa: PendingAction) -> bool:
    needed = Power(pa.required_power) if pa.required_power else None
    return has_power(role, frozenset(Power(p) for p in powers), needed)


def require_verified_phone(ctx: Ctx) -> None:
    if not ctx.biz.verified_phone:
        raise Problem(
            409,
            "phone-not-verified",
            "The ad can't go live until the owner's mobile number is verified.",
        )


async def decide(
    ctx: Ctx,
    pa: PendingAction,
    decision: str,
    payload: dict[str, Any] | None,
    *,
    from_core: bool = False,
) -> PendingAction:
    if not ctx.actor.human:
        raise Problem(
            403, "requires-human", "Only a person can approve or reject an approval card."
        )
    # An owner can press the button while Core delivers the decision. Both paths
    # must see the committed outcome before deciding whether to run an executor.
    await ctx.session.flush()
    await ctx.session.refresh(pa, with_for_update=True)
    if pa.action == AGENT_REQUEST:
        if pa.payload.get("for_user") != ctx.actor.id:
            raise Problem(404, "not-found", "approval not found")
        if decision == "approve":
            raise Problem(
                409, "invalid-state-transition", "Confirm this request on the approvals page"
            )
        payload = None
    ctx.require_power(Power(pa.required_power) if pa.required_power else None)
    target = "approved" if decision == "approve" else "rejected"
    if payload and decision == "approve":
        target = "edited"
    if pa.status != "pending":
        same = (pa.status in {"approved", "edited", "executed"} and decision == "approve") or (
            pa.status == "rejected" and decision == "reject"
        )
        if same:
            return pa
        raise Problem(
            409, "invalid-state-transition", "This card is out of date", current_status=pa.status
        )
    if pa.action == "publish" and decision == "approve":
        require_verified_phone(ctx)
    pa.status = target
    pa.decided_by = ctx.actor.id
    pa.decided_by_name = ctx.actor.name
    pa.decided_at = ctx.now
    pa.version += 1
    if payload:
        pa.payload = {**pa.payload, "edits": payload}
    if pa.approval_request_id and ctx.rt.settings.resana and not from_core:
        try:
            await ctx.rt.platform.decide_approval(
                pa.approval_request_id,
                decision=decision,
                decided_by=ctx.actor.id,
                payload=payload,
                user_token=ctx.actor.token,
            )
        except (PlatformError, PlatformUnavailable) as exc:
            # A linked decision may already have been rejected in Core. Roll back
            # here instead of acting on a conflicting or unconfirmed approval.
            log.warning("approval.relay_failed", pending_action=pa.id, error=type(exc).__name__)
            if isinstance(exc, PlatformError) and exc.status in (403, 404, 409):
                raise Problem(
                    409, "invalid-state-transition", "Check the approval in Resana."
                ) from exc
            raise Problem(503, "platform-unavailable", "Try again after Core reconnects.") from exc
    if pa.action == AGENT_REQUEST:
        forget_values(pa)
        return pa
    label = LABELS.get(pa.action, pa.action)
    verb = "approved" if decision == "approve" else "rejected"
    await ctx.log("approval_decided", f"“{label}” {verb}", hire_id=pa.hire_id, approval_ref=pa.id)
    if decision == "approve":
        await execute(ctx, pa)
    else:
        handler = REJECTORS.get(pa.action)
        if handler is not None:
            await handler(ctx, pa)
    return pa


async def execute(ctx: Ctx, pa: PendingAction) -> None:
    if pa.executed_at is not None:
        return
    handler = EXECUTORS.get(pa.action)
    if handler is None:
        raise Problem(409, "invalid-state-transition", f"no executor for {pa.action}")
    await handler(ctx, pa)
    pa.executed_at = ctx.now
    pa.status = "executed"


async def save_requires_human_draft(
    ctx: Ctx, *, action: str, hire_id: str | None, summary: str, payload: dict[str, Any]
) -> str:
    draft_id = new_id("pa")
    async with tenant_session(ctx.rt.sessionmaker, ctx.tenant) as session:
        session.add(
            PendingAction(
                id=draft_id,
                tenant_id=ctx.tenant,
                hire_id=hire_id,
                action=action,
                summary=summary,
                payload=payload,
                required_power=Power.DECIDE.value,
                created_by=ctx.actor.kind,
                status="pending",
            )
        )
    return draft_id


def forget_values(pa: PendingAction) -> None:
    """What the request carried (a message, a phone number) is not kept once it is decided."""
    if pa.action == AGENT_REQUEST:
        pa.payload = {k: pa.payload.get(k) for k in ("name", "for_user", "page")}


def approval_out(pa: PendingAction, hire: HireProject | None, *, can: bool) -> schemas.ApprovalOut:
    return schemas.ApprovalOut(
        id=pa.id,
        action=pa.action,
        hire_id=pa.hire_id,
        role_title=hire.role_title if hire else None,
        summary=pa.summary,
        payload={k: pa.payload.get(k) for k in ("name", "values", "page")}
        if pa.action == AGENT_REQUEST
        else pa.payload,
        required_power=pa.required_power,
        status=pa.status,
        approval_request_id=pa.approval_request_id,
        created_at=pa.created_at,
        can_decide=can and pa.status == "pending",
        version=pa.version,
    )
