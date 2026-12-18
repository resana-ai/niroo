from sqlalchemy import ColumnElement, delete, or_, select

from niroo_api import schemas
from niroo_api.models import Candidate, HireProject, PendingAction, PoolEntry
from niroo_api.services import approvals, messaging, views
from niroo_api.services.context import Ctx, get_or_404
from niroo_common.ids import new_id
from niroo_common.platform import PlatformError, PlatformUnavailable
from niroo_common.problems import Problem
from niroo_common.telemetry import business_counter, get_logger
from niroo_domain import pool as rules
from niroo_domain.intake import HireNeeds
from niroo_domain.states import COLLECTING_CANDIDATES, CandidateStatus

log = get_logger("niroo.api.talent")
POOL = business_counter(
    "niroo_talent_pool_total", "Talent pool joins, departures and invitations", ("event",)
)
ANSWERED = ("approved", "edited", "executed", "rejected")


def _first_name(candidate: Candidate) -> str:
    return candidate.full_name.split()[0] if candidate.full_name else ""


def _same_person(candidate: Candidate) -> ColumnElement[bool]:
    clauses: list[ColumnElement[bool]] = [Candidate.id == candidate.id]
    if candidate.phone_hash and candidate.added_by == "owner":  # a typed number proves nothing
        clauses.append(Candidate.phone_hash == candidate.phone_hash)
    if candidate.channel_identity_ref:
        clauses.append(Candidate.channel_identity_ref == candidate.channel_identity_ref)
    return or_(*clauses)


async def _entries_of(ctx: Ctx, candidate: Candidate) -> list[PoolEntry]:
    rows = (
        await ctx.session.scalars(
            select(PoolEntry)
            .join(Candidate, Candidate.id == PoolEntry.candidate_id)
            .where(_same_person(candidate))
            .order_by(PoolEntry.joined_at.desc())
        )
    ).all()
    return list(rows)


async def membership(ctx: Ctx, candidate: Candidate) -> PoolEntry | None:
    return next((e for e in await _entries_of(ctx, candidate) if e.expires_at > ctx.now), None)


def offerable(ctx: Ctx, candidate: Candidate) -> bool:
    return (
        ctx.biz.pool_enabled
        and candidate.completed_at is not None
        and not candidate.unsubscribed
        and candidate.status == CandidateStatus.REJECTED
    )


async def offer(ctx: Ctx, candidate: Candidate) -> bool:
    if not offerable(ctx, candidate) or await membership(ctx, candidate) is not None:
        return False
    sent = await messaging.to_candidate(
        ctx,
        candidate,
        kind="pool_offer",
        text=rules.offer_text(ctx.biz.name),
        buttons=[
            [
                {"text": "Yes, keep me in mind", "data": "pool:yes"},
                {"text": "No, thanks", "data": "pool:no"},
            ]
        ],
    )
    return sent is not None


async def _grant(ctx: Ctx, candidate: Candidate) -> str:
    ref = f"niroo:{new_id('cns')}"
    if not ctx.rt.settings.resana or not candidate.phone_e164 or candidate.claimed_phone_hash:
        return ref
    try:
        grant = await ctx.rt.platform.grant(
            candidate_id=candidate.id,
            phone=candidate.phone_e164,
            purpose="niroo.talent_pool",
            tenant=ctx.biz.resana_org_id or ctx.tenant,
        )
    except (PlatformError, PlatformUnavailable) as exc:
        log.warning("pool.core_grant_failed", candidate_id=candidate.id, error=type(exc).__name__)
        return ref
    return str(grant.get("id", "")) or ref


async def join(ctx: Ctx, candidate: Candidate) -> PoolEntry:
    if not offerable(ctx, candidate):
        raise Problem(
            409,
            "invalid-state-transition",
            "This business isn't keeping a talent pool for this application.",
        )
    hire = await get_or_404(ctx.session, HireProject, candidate.hire_id, label="hire")
    for old in await _entries_of(ctx, candidate):
        await ctx.session.delete(old)
    await ctx.session.flush()
    entry = PoolEntry(
        id=new_id("pool"),
        tenant_id=ctx.tenant,
        business_id=ctx.tenant,
        candidate_id=candidate.id,
        source_hire_id=hire.id,
        role_title=hire.role_title,
        city=HireNeeds.from_dict(hire.needs).city,
        band=candidate.band,
        consent_ref=await _grant(ctx, candidate),
        joined_at=ctx.now,
        expires_at=ctx.now + rules.TERM,
    )
    ctx.session.add(entry)
    await ctx.session.flush()
    POOL.labels("joined").inc()
    await ctx.log(
        "pool_joined",
        f"{candidate.display_name or views.DEFAULT_NAME} joined your talent pool for 12 months",
        hire_id=hire.id,
    )
    return entry


async def leave(ctx: Ctx, candidate: Candidate) -> int:
    entries = await _entries_of(ctx, candidate)
    for entry in entries:
        await ctx.session.delete(entry)
    await ctx.session.flush()
    if entries:
        POOL.labels("left").inc(len(entries))
        await ctx.log(
            "pool_left",
            f"{candidate.display_name or views.DEFAULT_NAME} left your talent pool",
            hire_id=candidate.hire_id,
        )
    return len(entries)


async def answer(ctx: Ctx, candidate: Candidate, wants: bool) -> schemas.PoolAnswerOut:
    if wants:
        entry = await join(ctx, candidate)
        return schemas.PoolAnswerOut(
            member=True, business_name=ctx.biz.name, expires_at=entry.expires_at
        )
    await leave(ctx, candidate)
    return schemas.PoolAnswerOut(member=False, business_name=ctx.biz.name, expires_at=None)


async def listing(ctx: Ctx) -> list[schemas.PoolEntryOut]:
    rows = (
        await ctx.session.execute(
            select(PoolEntry, Candidate)
            .join(Candidate, Candidate.id == PoolEntry.candidate_id)
            .where(PoolEntry.business_id == ctx.tenant, PoolEntry.expires_at > ctx.now)
            .order_by(PoolEntry.joined_at.desc())
        )
    ).all()
    return [
        schemas.PoolEntryOut(
            id=entry.id,
            candidate_id=entry.candidate_id,
            display_name=cand.display_name or views.DEFAULT_NAME,
            role_title=entry.role_title,
            city=entry.city,
            band=entry.band,
            source_hire_id=entry.source_hire_id,
            joined_at=entry.joined_at,
            expires_at=entry.expires_at,
            last_invited_at=entry.last_invited_at,
        )
        for entry, cand in rows
    ]


async def remove(ctx: Ctx, entry_id: str) -> None:
    ctx.require_owner()
    entry = await get_or_404(ctx.session, PoolEntry, entry_id, label="talent pool entry")
    await ctx.session.delete(entry)
    await ctx.log("pool_removed", f"Removed from your talent pool: {entry.role_title}")


async def _members(ctx: Ctx) -> list[rules.Member]:
    rows = (
        await ctx.session.execute(
            select(PoolEntry, Candidate)
            .join(Candidate, Candidate.id == PoolEntry.candidate_id)
            .where(
                PoolEntry.business_id == ctx.tenant,
                PoolEntry.expires_at > ctx.now,
                Candidate.unsubscribed.is_(False),
            )
        )
    ).all()
    return [
        rules.Member(
            entry_id=entry.id,
            candidate_id=entry.candidate_id,
            role_title=entry.role_title,
            city=entry.city,
            band=entry.band,
            joined_at=entry.joined_at,
            last_invited_at=entry.last_invited_at,
        )
        for entry, _ in rows
    ]


async def suggest(ctx: Ctx, hire: HireProject, url: str) -> PendingAction | None:
    if not ctx.biz.pool_enabled or hire.published_at is not None:
        return None
    decided = await ctx.session.scalar(
        select(PendingAction.id).where(
            PendingAction.hire_id == hire.id,
            PendingAction.action == "pool_invite",
            PendingAction.status.in_(ANSWERED),
        )
    )
    if decided is not None:
        return None
    chosen = rules.pick(
        await _members(ctx),
        role_title=hire.role_title,
        city=HireNeeds.from_dict(hire.needs).city,
        now=ctx.now,
    )
    if not chosen:
        return None
    names = []
    for member in chosen:
        cand = await ctx.session.get(Candidate, member.candidate_id)
        names.append(cand.display_name if cand and cand.display_name else views.DEFAULT_NAME)
    return await approvals.open_action(
        ctx,
        action="pool_invite",
        hire_id=hire.id,
        summary=(
            f"Invite {views.plural(len(chosen), 'person', 'people')} from your talent pool to "
            f"“{hire.role_title}” before anyone else: {', '.join(names)}"
        ),
        payload={
            "entry_ids": [m.entry_id for m in chosen],
            "names": names,
            "url": url,
            "count": len(chosen),
            "preview": rules.invite_text("", ctx.biz.name, hire.role_title, url),
        },
    )


async def _already_applied(ctx: Ctx, hire: HireProject, candidate: Candidate) -> bool:
    found = await ctx.session.scalar(
        select(Candidate.id).where(Candidate.hire_id == hire.id, _same_person(candidate)).limit(1)
    )
    return found is not None


async def _send(ctx: Ctx, hire: HireProject, pa: PendingAction) -> int:
    ids = list(pa.payload.get("entry_ids") or [])
    edits = pa.payload.get("edits") or {}
    if isinstance(edits.get("entry_ids"), list):
        ids = [i for i in ids if i in edits["entry_ids"]]
    url = str(pa.payload.get("url") or "")
    rows = (
        await ctx.session.scalars(
            select(PoolEntry).where(PoolEntry.id.in_(ids), PoolEntry.expires_at > ctx.now)
        )
    ).all()
    sent = 0
    for entry in rows:
        cand = await ctx.session.get(Candidate, entry.candidate_id)
        if cand is None or cand.unsubscribed or await _already_applied(ctx, hire, cand):
            continue
        message = await messaging.to_candidate(
            ctx,
            cand,
            kind="pool_invite",
            text=rules.invite_text(_first_name(cand), ctx.biz.name, hire.role_title, url),
            sms_fallback=True,
        )
        if message is not None:
            entry.last_invited_at = ctx.now
            entry.last_invited_hire_id = hire.id
            sent += 1
    pa.payload = {**pa.payload, "deferred": False, "sent": sent}
    POOL.labels("invited").inc(sent)
    await ctx.log(
        "pool_invited",
        f"{views.plural(sent, 'person', 'people')} from your talent pool invited to “{hire.role_title}”",
        hire_id=hire.id,
        approval_ref=pa.id,
    )
    return sent


@approvals.executor("pool_invite")
async def execute_invite(ctx: Ctx, pa: PendingAction) -> None:
    hire = await get_or_404(ctx.session, HireProject, pa.hire_id or "", label="hire")
    if hire.published_at is None:
        pa.payload = {**pa.payload, "deferred": True}
        await ctx.log(
            "pool_invite_deferred",
            "Your talent pool will be invited as soon as the ad is live",
            hire_id=hire.id,
            approval_ref=pa.id,
        )
        return
    if hire.state not in COLLECTING_CANDIDATES or not hire.collecting:
        raise Problem(
            409,
            "hire-not-active",
            "This project isn't taking applications right now.",
            state=hire.state,
        )
    await _send(ctx, hire, pa)


async def release(ctx: Ctx, hire: HireProject) -> int:
    sent = 0
    for pa in (
        await ctx.session.scalars(
            select(PendingAction).where(
                PendingAction.hire_id == hire.id,
                PendingAction.action == "pool_invite",
                PendingAction.status == "executed",
            )
        )
    ).all():
        if pa.payload.get("deferred"):
            sent += await _send(ctx, hire, pa)
    return sent


async def expire(ctx: Ctx) -> int:
    result = await ctx.session.execute(
        delete(PoolEntry).where(PoolEntry.expires_at <= ctx.now).returning(PoolEntry.id)
    )
    return len(result.all())
