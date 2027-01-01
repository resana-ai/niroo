import contextlib
import json
import re
from datetime import date

from sqlalchemy import select

from niroo_api import schemas
from niroo_api.models import (
    AutonomySetting,
    Availability,
    Business,
    BusinessMember,
    MemoryItem,
    MessageTemplate,
)
from niroo_api.services.context import Ctx
from niroo_common.ids import new_id
from niroo_common.integrations.llm import prompt
from niroo_common.platform import PlatformError, PlatformUnavailable
from niroo_common.problems import Problem
from niroo_domain import messages
from niroo_domain.jalali import TEHRAN, fa_weekday
from niroo_domain.timeparse import Availability as Avail
from niroo_domain.timeparse import WeeklySlot, parse_availability


async def autonomy(ctx: Ctx) -> schemas.AutonomyIO:
    row = await ctx.session.get(AutonomySetting, ctx.tenant)
    if row is None:
        return schemas.AutonomyIO()
    return schemas.AutonomyIO(
        profile=row.profile,
        auto_actions=row.auto_actions,
        daily_caps=row.daily_caps,
        quiet_hours=row.quiet_hours,
    )


async def put_autonomy(ctx: Ctx, body: schemas.AutonomyIO) -> schemas.AutonomyIO:
    ctx.require_owner()
    if not ctx.actor.human:
        raise Problem(
            403, "requires-human", "Only the owner can change how much Niroo does on its own."
        )
    row = await ctx.session.get(AutonomySetting, ctx.tenant)
    if row is None:
        row = AutonomySetting(business_id=ctx.tenant, tenant_id=ctx.tenant)
        ctx.session.add(row)
    caps = {
        "auto_messages": min(max(body.daily_caps.get("auto_messages", 50), 0), 200),
        "invites": min(max(body.daily_caps.get("invites", 20), 0), 50),
    }
    row.profile = body.profile
    row.auto_actions = list(dict.fromkeys(body.auto_actions))
    row.daily_caps = caps
    row.quiet_hours = body.quiet_hours
    row.version = (row.version or 1) + 1
    await ctx.log("autonomy_changed", f"Autonomy level: {body.profile.replace('_', ' ')}")
    return await autonomy(ctx)


def _avail_out(
    row: Availability, *, confirmed: bool, override: Avail | None = None
) -> schemas.AvailabilityOut:
    if override is not None:
        slots = [
            schemas.WeeklySlotIO(weekday=s.weekday, start=s.start, end=s.end)
            for s in override.weekly_slots
        ]
        exceptions = list(override.exceptions)
        summary = override.summary()
    else:
        slots = [schemas.WeeklySlotIO(**s) for s in row.weekly_slots]
        exceptions = [date.fromisoformat(d) for d in row.exceptions]
        summary = Avail(
            [WeeklySlot(s.weekday, s.start, s.end) for s in slots], exceptions
        ).summary()
    return schemas.AvailabilityOut(
        weekly_slots=slots,
        exceptions=exceptions,
        summary=summary,
        timezone=row.timezone,
        session_minutes=row.session_minutes,
        gap_minutes=row.gap_minutes,
        confirmed=confirmed,
        version=row.version,
    )


def _default_availability(ctx: Ctx) -> Availability:
    return Availability(
        business_id=ctx.tenant,
        tenant_id=ctx.tenant,
        weekly_slots=[],
        exceptions=[],
        timezone="Asia/Tehran",
        session_minutes=20,
        gap_minutes=10,
        version=1,
    )


async def get_availability(ctx: Ctx) -> schemas.AvailabilityOut:
    row = await ctx.session.get(Availability, ctx.tenant) or _default_availability(ctx)
    return _avail_out(row, confirmed=row.version > 1 or bool(row.weekly_slots))


def _check_hours(slots: list[WeeklySlot]) -> None:
    previous: WeeklySlot | None = None
    for slot in sorted(slots):
        if (
            not _HHMM.fullmatch(slot.start)
            or not _HHMM.fullmatch(slot.end)
            or slot.start >= slot.end
        ):
            raise Problem(422, "validation-error", "Choose a valid start time before the end time.")
        if previous and slot.weekday == previous.weekday and slot.start < previous.end:
            raise Problem(
                422, "validation-error", "Interview hours on the same day cannot overlap."
            )
        previous = slot


async def put_availability(ctx: Ctx, body: schemas.AvailabilityIn) -> schemas.AvailabilityOut:
    ctx.require_power(None)
    parsed: Avail | None = None
    if body.text:
        today = ctx.now.astimezone(TEHRAN).date()
        parsed = parse_availability(body.text, today)
        if parsed.empty:
            parsed = await _ai_availability(ctx, body.text, today) or parsed
        if parsed.empty:
            raise Problem(
                422,
                "validation-error",
                "I couldn't make out the days and times; try “Saturday and Sunday, 4 to 7 pm”.",
            )

    # Assemble and validate the entire proposal before any write. Free-form hours do
    # not cancel existing days off. Only an explicit exceptions list replaces them.
    if body.confirm:
        # The business exists even when no hours have been saved. Serialize the first
        # two confirmations as well as subsequent edits before comparing the version.
        await ctx.session.scalar(
            select(Business.id).where(Business.id == ctx.tenant).with_for_update()
        )
    row = await ctx.session.get(Availability, ctx.tenant, populate_existing=True)
    if row is None:
        row = _default_availability(ctx)
    if body.expected_version is not None and body.expected_version != row.version:
        raise Problem(412, "version-conflict", current_version=row.version)
    slots = [WeeklySlot(**s) for s in row.weekly_slots]
    exceptions = [date.fromisoformat(d) for d in row.exceptions]
    if parsed is not None:
        slots = parsed.weekly_slots
        exceptions.extend(parsed.exceptions)
    if body.weekly_slots is not None:
        slots = [WeeklySlot(s.weekday, s.start, s.end) for s in body.weekly_slots]
    if body.exceptions is not None:
        exceptions = list(body.exceptions)
    _check_hours(slots)
    proposal = _avail_out(row, confirmed=False, override=Avail(slots, sorted(set(exceptions))))
    if body.session_minutes is not None:
        proposal.session_minutes = body.session_minutes
    if body.gap_minutes is not None:
        proposal.gap_minutes = body.gap_minutes
    if not body.confirm:
        return proposal

    row.weekly_slots = [s.model_dump() for s in proposal.weekly_slots]
    row.exceptions = [d.isoformat() for d in proposal.exceptions]
    row.session_minutes = proposal.session_minutes
    row.gap_minutes = proposal.gap_minutes
    if body.text or body.weekly_slots is not None:
        row.source_text = body.text if body.weekly_slots is None else None
    row.version += 1
    ctx.session.add(row)
    await ctx.session.flush()
    out = _avail_out(row, confirmed=True)
    await ctx.log("availability_set", f"Interview hours: {out.summary}")
    await remember(ctx, "interview_hours", out.summary)
    return out


async def _ai_availability(ctx: Ctx, text: str, today: date) -> Avail | None:
    if not ctx.rt.ai.available:
        return None
    data = await ctx.rt.ai.json(
        prompt("availability"),
        json.dumps(
            {"today": today.isoformat(), "weekday": fa_weekday(today), "sentence": text},
            ensure_ascii=False,
        ),
    )
    if not data:
        return None
    slots = []
    for item in data.get("weekly_slots") or []:
        start, end = str(item.get("start", "")), str(item.get("end", ""))
        weekday = item.get("weekday")
        if (
            isinstance(weekday, int)
            and 0 <= weekday <= 6
            and _HHMM.match(start)
            and _HHMM.match(end)
            and start < end
        ):
            slots.append(WeeklySlot(weekday, start, end))
    exceptions = []
    for raw in data.get("exceptions") or []:
        with contextlib.suppress(ValueError):
            day = date.fromisoformat(str(raw))
            if day >= today:
                exceptions.append(day)
    return Avail(slots, exceptions) if slots else None


_HHMM = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d$")


async def remember(ctx: Ctx, key: str, value: str) -> None:
    row = await ctx.session.scalar(
        select(MemoryItem).where(MemoryItem.business_id == ctx.tenant, MemoryItem.key == key)
    )
    if row is None:
        row = MemoryItem(
            id=new_id("mem"), tenant_id=ctx.tenant, business_id=ctx.tenant, key=key, value=value
        )
        ctx.session.add(row)
    else:
        row.value = value[:500]
    if ctx.rt.settings.resana:
        with contextlib.suppress(PlatformError, PlatformUnavailable):
            stored = await ctx.rt.platform.put_memory(tenant=ctx.tenant, key=key, value=value)
            row.external_ref = str(stored.get("id")) or None
    await ctx.session.flush()


async def templates(ctx: Ctx) -> schemas.TemplatesIO:
    rows = {
        r.kind: r
        for r in (
            await ctx.session.scalars(
                select(MessageTemplate).where(MessageTemplate.business_id == ctx.tenant)
            )
        ).all()
    }
    tone = ctx.biz.tone if ctx.biz.tone in {"friendly", "formal"} else "friendly"
    items = []
    for kind in messages.Kind:
        row = rows.get(kind.value)
        items.append(
            schemas.TemplateIO(
                kind=kind.value,
                body=row.body if row else messages.DEFAULTS[(kind, tone)],
                approved_for_auto=row.approved_for_auto
                if row
                else kind in {messages.Kind.ACK, messages.Kind.REVIEWING},
            )
        )
    return schemas.TemplatesIO(tone=tone, items=items)


async def put_templates(ctx: Ctx, body: schemas.TemplatesIO) -> schemas.TemplatesIO:
    ctx.require_owner()
    problems = {t.kind: messages.validate_template(t.kind, t.body) for t in body.items}
    bad = {k: v for k, v in problems.items() if v}
    if bad:
        raise Problem(422, "validation-error", "A message template isn't valid", problems=bad)
    ctx.biz.tone = body.tone
    existing = {
        r.kind: r
        for r in (
            await ctx.session.scalars(
                select(MessageTemplate).where(MessageTemplate.business_id == ctx.tenant)
            )
        ).all()
    }
    for item in body.items:
        row = existing.get(item.kind)
        auto = item.approved_for_auto and item.kind in {"ack", "reviewing"}
        if row is None:
            ctx.session.add(
                MessageTemplate(
                    id=new_id("tpl"),
                    tenant_id=ctx.tenant,
                    business_id=ctx.tenant,
                    kind=item.kind,
                    body=item.body,
                    approved_for_auto=auto,
                )
            )
        else:
            row.body = item.body
            row.approved_for_auto = auto
    await ctx.session.flush()
    await ctx.log("templates_changed", "Message templates updated")
    return await templates(ctx)


def _member(ctx: Ctx) -> BusinessMember:
    if ctx.member is None:
        raise Problem(403, "forbidden")
    return ctx.member


async def notifications(ctx: Ctx) -> schemas.NotificationsIO:
    m = _member(ctx)
    return schemas.NotificationsIO(
        preferred_channel=m.preferred_channel,
        quiet_start=m.quiet_start,
        quiet_end=m.quiet_end,
        digest_enabled=m.digest_enabled,
        digest_at=m.digest_at,
    )


async def patch_notifications(
    ctx: Ctx, body: schemas.NotificationsPatch
) -> schemas.NotificationsIO:
    m = _member(ctx)
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(m, field, value)
    return await notifications(ctx)


async def calendar(ctx: Ctx) -> schemas.CalendarIO:
    return schemas.CalendarIO(connection_id=ctx.biz.calendar_connection_id)


async def put_calendar(ctx: Ctx, body: schemas.CalendarIO) -> schemas.CalendarIO:
    ctx.require_owner()
    ctx.biz.calendar_connection_id = body.connection_id
    await ctx.log(
        "calendar_changed", "Calendar connected" if body.connection_id else "Calendar disconnected"
    )
    return await calendar(ctx)


async def memory(ctx: Ctx) -> list[schemas.MemoryItemOut]:
    ctx.require_owner()
    rows = (
        await ctx.session.scalars(
            select(MemoryItem).where(MemoryItem.business_id == ctx.tenant).order_by(MemoryItem.key)
        )
    ).all()
    return [
        schemas.MemoryItemOut(id=r.id, key=r.key, value=r.value, updated_at=r.updated_at)
        for r in rows
    ]


async def forget(ctx: Ctx, item_id: str) -> None:
    ctx.require_owner()
    row = await ctx.session.get(MemoryItem, item_id)
    if row is None or row.business_id != ctx.tenant:
        raise Problem(404, "not-found")
    if ctx.rt.settings.resana and row.external_ref:
        try:
            await ctx.rt.platform.delete_memory(row.external_ref)
        except PlatformError as exc:
            if exc.status != 404:
                raise Problem(503, "upstream-unavailable") from exc
        except PlatformUnavailable as exc:
            raise Problem(503, "upstream-unavailable") from exc
    await ctx.session.delete(row)
    await ctx.log("memory_deleted", "An item was removed from Niroo's memory")
