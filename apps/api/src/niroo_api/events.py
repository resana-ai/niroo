import asyncio
import contextlib
import hashlib
import json
import time
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import Select, delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from niroo_api.db import SYSTEM_TENANT, set_tenant, tenant_session
from niroo_api.models import (
    Business,
    BusinessMember,
    Candidate,
    ChannelLink,
    HireProject,
    OutboxEvent,
    PendingAction,
    PoolEntry,
    ProcessedEvent,
    Publication,
    ScreeningSession,
)
from niroo_api.runtime import Runtime
from niroo_api.services import approvals, billing, candidates, companion, talent
from niroo_api.services.context import Actor, Ctx
from niroo_common.delivery import Verdict, core_says, first_time, kafka_says, kind_of
from niroo_common.events import CloudEvent
from niroo_common.ids import new_id
from niroo_common.paths import segment
from niroo_common.platform import PlatformError
from niroo_common.telemetry import business_counter, business_gauge, get_logger
from niroo_domain.text import hash_phone, normalize_phone

log = get_logger("niroo.api.events")
CONSUMER = "niroo-api"
# calls that wait in the outbox until the other service takes them; they never go on the bus
ANSWERS = "core-dsr-answers"
# an event of Core that could not be handled is kept here too, and handled again from here
INCOMING = "incoming"
CALLS = (ANSWERS, candidates.FILE_DELETES, INCOMING)
SET_ASIDE = business_counter(
    "niroo_events_set_aside_total", "Outbox rows the receiver refused for good", ("topic",)
)
REFUSED = business_gauge(
    "niroo_outbox_refused",
    "Rows set aside, by kind (deletion = about a person's erased or exported data); alert above 0",
    ("kind",),
)
WAITING = business_gauge(
    "niroo_outbox_oldest_waiting_seconds", "Age of the oldest event or call still waiting"
)
TOPICS = [
    "core.approval",
    "core.job",
    "core.entitlement",
    "core.contact",
    "core.dsr",
    "core.consent",
    "core.user",
    "core.companion",
]
# what the agent and the sourcing service could not handle: kept in the outbox like the rest
DEAD = [
    f"{topic}.dlq"
    for topic in (
        "niroo-int.outbound",
        "niroo-int.session",
        "niroo-int.publication",
        "niroo.job",
        "niroo.hire",
    )
]


async def deliver(
    session: AsyncSession,
    due: Select[OutboxEvent],
    send: Callable[[OutboxEvent], Awaitable[object]],
    says: Callable[[Exception], Verdict],
    batch: int,
    *,
    forget: bool = False,
) -> tuple[int, bool]:
    """Send the due events, oldest first. Returns how many are dealt with (sent or set aside), and
    whether nothing had to wait. A row set aside keeps its content and the mark ``refused``; one of
    ``CALLS`` about a person's data is marked and stays open. ``forget``: once it is done, the copy
    of the person's data is not kept here."""
    dealt = 0
    topics: set[str] = set()
    keys: set[str] = set()
    while True:
        held = len(topics) + len(keys)
        rows = (
            await session.scalars(
                due.where(
                    OutboxEvent.published_at.is_(None),
                    OutboxEvent.topic.not_in(topics),
                    OutboxEvent.key.not_in(keys),
                )
                .order_by(OutboxEvent.id)
                .limit(batch)
                .with_for_update(skip_locked=True)
            )
        ).all()
        for row in rows:
            if row.topic in topics or row.key in keys:
                continue
            about = {"event_id": row.id, "topic": row.topic, "key": row.key}
            try:
                await send(row)
            except Exception as exc:
                verdict = says(exc)
                about |= {"error": type(exc).__name__, "status": str(getattr(exc, "status", ""))}
                if verdict in ("away", "scope"):
                    if first_time(row.id):
                        log.warning("outbox.waits", reason=verdict, **about)
                    return dealt, False
                if verdict != "refused":
                    if first_time(row.id):
                        log.error(  # noqa: TRY400 - a stack trace can hold the stored text
                            "outbox.event_held", held=verdict, **about
                        )
                    if verdict == "topic":
                        topics.add(row.topic)
                    else:
                        keys.add(row.key)
                    continue
                private = row.topic in CALLS and row.topic != INCOMING
                private = private or row.refused == "deletion"
                row.refused = "deletion" if private else kind_of(row.payload)
                if first_time(f"aside:{row.id}"):
                    log.error(  # noqa: TRY400
                        "outbox.event_set_aside", kind=row.refused, **about
                    )
                    SET_ASIDE.labels(row.topic).inc()
                if row.topic in CALLS and row.refused == "deletion":
                    keys.add(row.key)
                    continue
            else:
                # sent on to another service: the mark stays until a person saw that it was done
                if row.refused != "deletion" or row.topic in CALLS:
                    row.refused = None
                if forget and row.topic in CALLS:
                    row.payload = b""
            row.published_at = datetime.now(UTC)
            dealt += 1
        if len(topics) + len(keys) == held:
            return dealt, not held


async def relay_once(rt: Runtime, batch: int = 200) -> int:
    async def publish(row: OutboxEvent) -> None:
        await rt.publisher.publish(row.topic, row.key, row.payload)

    async with tenant_session(rt.sessionmaker, SYSTEM_TENANT) as session:
        due = select(OutboxEvent).where(
            OutboxEvent.topic.not_in(CALLS),
            or_(OutboxEvent.refused.is_(None), OutboxEvent.refused != "deletion"),
        )
        sent, _ = await deliver(session, due, publish, kafka_says, batch)
    return sent


async def calls_once(rt: Runtime, batch: int = 20) -> bool:
    """Make the stored calls: answers to Core's data requests, CV files to delete, and events that
    could not be handled before. ``False`` while one of them still has to wait."""
    passed_on = False

    async def call(row: OutboxEvent) -> None:
        nonlocal passed_on
        if row.topic not in CALLS:
            await rt.publisher.publish(row.topic, row.key, row.payload)
            passed_on = True
            return
        if row.topic == INCOMING:
            await handler(rt)(CloudEvent.from_bytes(row.payload))
            return
        body = json.loads(row.payload)
        if row.topic == ANSWERS:
            await rt.platform.dsr_result(row.key, result=body)
            return
        try:
            await candidates.delete_file(rt, body["key"], body["business"])
        except PlatformError as exc:
            if exc.status == 404:  # it is gone, and that is all we asked for
                return
            if exc.status in (400, 403, 409):  # never given up: the file may still be there
                raise RuntimeError(f"the file store answered {exc.status}") from exc
            raise

    def says(exc: Exception) -> Verdict:
        """Core and the file store are two services: one being away does not stop the other."""
        verdict = core_says(exc)
        return "topic" if verdict in ("away", "scope") else verdict

    def judge(exc: Exception) -> Verdict:
        """An event that failed again for a reason of its own is set aside again."""
        verdict = says(exc)
        return "refused" if verdict == "record" else verdict

    own = [topic for topic in CALLS if topic != INCOMING]
    open_deletions = (OutboxEvent.refused == "deletion") & OutboxEvent.topic.not_in(own)
    async with tenant_session(rt.sessionmaker, SYSTEM_TENANT) as session:
        due = select(OutboxEvent).where(OutboxEvent.topic.in_(own))
        _, called = await deliver(session, due, call, says, batch, forget=True)
    async with tenant_session(rt.sessionmaker, SYSTEM_TENANT) as session:
        due = select(OutboxEvent).where(or_(OutboxEvent.topic == INCOMING, open_deletions))
        _, handled = await deliver(session, due, call, judge, batch, forget=True)
    return called and handled and not passed_on


async def keep(rt: Runtime, topic: str, payload: bytes) -> str:
    """Store an event of the bus that could not be handled, here or in another service of Niroo.
    Returns its mark; ``deletion`` stays open and is tried again."""
    try:
        subject = json.loads(payload).get("subject")
    except ValueError, AttributeError:
        subject = None
    private = kind_of(payload) == "deletion" or topic in ("core.dsr", "core.user")
    mark = "deletion" if private else "entry"
    origin = topic.removesuffix(".dlq")
    row = insert(
        OutboxEvent
    ).values(
        id="in_" + hashlib.sha256(payload).hexdigest()[:32],  # read twice, it is still one row
        topic=INCOMING if origin == topic else origin,
        key=str(subject or topic)[:80],
        payload=payload,
        published_at=None if private else datetime.now(UTC),
        refused=mark,
    )
    async with tenant_session(rt.sessionmaker, SYSTEM_TENANT) as session:
        await session.execute(
            row.on_conflict_do_update(
                index_elements=[OutboxEvent.id],
                set_={"refused": mark, "published_at": row.excluded.published_at},
            )
        )
    return mark


async def measure(rt: Runtime) -> None:
    """The state of the outbox, read from the database: it survives a restart."""
    async with tenant_session(rt.sessionmaker, SYSTEM_TENANT) as session:
        marks = await session.execute(
            select(OutboxEvent.refused, func.count())
            .where(OutboxEvent.refused.is_not(None))
            .group_by(OutboxEvent.refused)
        )
        found = {str(kind): int(number) for kind, number in marks}
        oldest = await session.scalar(
            select(func.min(OutboxEvent.created_at)).where(
                OutboxEvent.published_at.is_(None), OutboxEvent.refused.is_(None)
            )
        )
    for kind in ("deletion", "entry"):
        REFUSED.labels(kind).set(found.get(kind, 0))
    WAITING.set((datetime.now(UTC) - oldest).total_seconds() if oldest else 0)


async def relay_forever(rt: Runtime, stop: asyncio.Event, interval: float = 0.3) -> None:
    calls_at = 0.0
    while not stop.is_set():
        try:
            if time.monotonic() >= calls_at and not await calls_once(rt):
                calls_at = time.monotonic() + 30
            sent = await relay_once(rt)
        except Exception as exc:
            log.warning("outbox.relay_failed", error=type(exc).__name__)
            sent = 0
        if not sent:
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(stop.wait(), timeout=interval)


async def purge_published(rt: Runtime, older_than: timedelta = timedelta(days=7)) -> None:
    async with tenant_session(rt.sessionmaker, SYSTEM_TENANT) as session:
        await session.execute(
            delete(OutboxEvent).where(
                OutboxEvent.published_at < datetime.now(UTC) - older_than,
                OutboxEvent.refused.is_(None),  # what was set aside waits for a person
            )
        )
        await session.execute(
            delete(ProcessedEvent).where(
                ProcessedEvent.processed_at < datetime.now(UTC) - timedelta(days=30)
            )
        )


async def business_of(rt: Runtime, tenant: str) -> str:
    """Core names a company by its own id; a business linked to it is found by that id too."""
    if tenant == SYSTEM_TENANT:
        return tenant
    async with tenant_session(rt.sessionmaker, SYSTEM_TENANT) as session:
        found: str | None = await session.scalar(
            select(Business.id).where(or_(Business.id == tenant, Business.resana_org_id == tenant))
        )
    return found or tenant


def handler(rt: Runtime) -> Any:
    async def handle(event: CloudEvent) -> None:
        fallback = event.data.get("org_id") if event.type == "core.entitlement.changed" else None
        tenant = await business_of(
            rt,
            event.tenant_id
            or event.data.get("tenant")
            or (fallback if isinstance(fallback, str) and fallback else SYSTEM_TENANT),
        )
        async with tenant_session(rt.sessionmaker, tenant) as session:
            fresh = await session.scalar(
                insert(ProcessedEvent)
                .values(consumer=CONSUMER, event_id=event.id)
                .on_conflict_do_nothing()
                .returning(ProcessedEvent.event_id)
            )
            if fresh is None:
                return
            business = await session.get(Business, tenant) if tenant != SYSTEM_TENANT else None
            ctx = Ctx(
                session=session,
                rt=rt,
                actor=Actor("system", "core", "Resana Core"),
                business=business,
            )
            route = ROUTES.get(event.type)
            if route is not None:
                await route(ctx, event.data)

    return handle


async def on_approval_decided(ctx: Ctx, data: dict[str, Any]) -> None:
    if ctx.business is None or data.get("product", "niroo") != "niroo":
        return
    if "org_id" in data and data["org_id"] != (ctx.biz.resana_org_id or ctx.tenant):
        return
    # Current Core emits the settled state. Older events carry the command.
    # An expiry or a request for edits is neither a yes nor a no.
    verdict = data.get("decision")
    if verdict not in ("approve", "approved", "reject", "rejected"):
        return
    approval_id = data.get("approval_id")
    if isinstance(approval_id, str) and approval_id:
        pa = await ctx.session.scalar(
            select(PendingAction)
            .where(PendingAction.approval_request_id == approval_id)
            .with_for_update()
        )
    elif "approval_id" not in data and isinstance(data.get("payload"), dict):
        # Legacy local cards have no Core ID. Never match an arbitrary NULL
        # or override the ID of an approval already bound to a different card.
        pa_id = data["payload"].get("pending_action_id")
        if not isinstance(pa_id, str) or not pa_id:
            return
        pa = await ctx.session.get(PendingAction, pa_id, with_for_update=True)
        if pa is not None and pa.approval_request_id:
            return
    else:
        return
    if pa is None or pa.tenant_id != ctx.tenant or pa.executed_at is not None:
        return
    decision = "approve" if verdict in ("approve", "approved") else "reject"
    if pa.status == "pending":
        if not data.get("decided_by"):
            return
        ctx.actor = Actor("user", str(data["decided_by"]), str(data.get("decided_by_name", "")))
        ctx.member = await ctx.session.scalar(
            select(BusinessMember).where(
                BusinessMember.business_id == pa.tenant_id,
                BusinessMember.resana_user_id == ctx.actor.id,
                BusinessMember.status == "active",
            )
        )
        if ctx.member is None:
            log.warning("approval.unknown_decider", pending_action=pa.id)
            return
        await approvals.decide(ctx, pa, decision, data.get("edited_payload"), from_core=True)
    elif pa.status in {"approved", "edited"}:
        await approvals.execute(ctx, pa)


async def on_job_published(ctx: Ctx, data: dict[str, Any]) -> None:
    hire_id = data.get("external_ref") or data.get("hire_id")
    if not hire_id:
        return
    hire = await ctx.session.get(HireProject, hire_id)
    if hire is None:
        return
    hire.resana_job_id = data.get("job_id")
    pub = await ctx.session.scalar(
        select(Publication).where(Publication.hire_id == hire_id, Publication.channel == "resana")
    )
    if pub is not None:
        pub.status = (
            "published" if data.get("status", "published") == "published" else "pending_review"
        )
        pub.url = data.get("url") or pub.url
        pub.posted_at = ctx.now


async def on_entitlement(ctx: Ctx, data: dict[str, Any]) -> None:
    if ctx.business is None or data.get("status", "paid") != "paid":
        return
    await billing.apply_resana_purchase(ctx, data)


async def on_unsubscribed(ctx: Ctx, data: dict[str, Any]) -> None:
    candidate_id = data.get("candidate_id")
    if candidate_id:
        candidate = await ctx.session.get(Candidate, candidate_id)
        if candidate is not None:
            candidate.unsubscribed = True
            await talent.leave(ctx, candidate)


async def on_consent_revoked(ctx: Ctx, data: dict[str, Any]) -> None:
    """Core names the grant that was withdrawn: the screening's or the talent pool's own."""
    grant_id = data.get("grant_id")
    if not grant_id:
        return
    pooled = await ctx.session.scalar(select(PoolEntry).where(PoolEntry.consent_ref == grant_id))
    if pooled is not None:
        member = await ctx.session.get(Candidate, pooled.candidate_id)
        if member is not None:
            await talent.leave(ctx, member)
        return
    candidate = await ctx.session.scalar(select(Candidate).where(Candidate.consent_ref == grant_id))
    if candidate is None:
        return
    candidate.unsubscribed = True
    await talent.leave(ctx, candidate)
    session = await ctx.session.scalar(
        select(ScreeningSession).where(ScreeningSession.candidate_id == candidate.id)
    )
    if session is not None and session.state == "started":
        session.state = "abandoned"
    candidate.consent_at = None


async def on_dsr(ctx: Ctx, data: dict[str, Any]) -> None:
    """Core's request about one person, by the contacts they proved are theirs: ``access`` sends
    back what Niroo keeps, ``delete`` erases it. Every business is searched."""
    products = data.get("products", ["niroo"])
    if (
        segment(data.get("dsr_id")) is None
        or not isinstance(products, list)
        or "niroo" not in products
    ):
        return
    await set_tenant(ctx.session, SYSTEM_TENANT)
    pepper = ctx.rt.settings.phone_pepper.get_secret_value().encode()
    phones = [normalize_phone(str(p)) for p in (data.get("subject") or {}).get("phones") or []]
    hashes = [hash_phone(phone, pepper) for phone in phones if phone]
    rows = (
        await ctx.session.scalars(select(Candidate).where(Candidate.phone_hash.in_(hashes)))
    ).all()
    found = [(candidate, candidate.tenant_id) for candidate in rows]
    summary: dict[str, Any] = {"records": len(found)}
    exported = []
    for candidate, tenant in found:
        await set_tenant(ctx.session, tenant)
        ctx.business = await ctx.session.get(Business, tenant)
        if data.get("kind") == "delete":
            await candidates.erase(ctx, candidate, reason="candidate")
        else:
            exported.append(await candidates.export(ctx, candidate))
    if data.get("kind") == "delete":
        # someone else's application that names this number keeps everything but the number
        claims = select(Candidate).where(Candidate.claimed_phone_hash.in_(hashes))
        await set_tenant(ctx.session, SYSTEM_TENANT)
        for other in (await ctx.session.scalars(claims)).all():
            await set_tenant(ctx.session, other.tenant_id)
            other.search_text = other.search_text.replace(f" {other.phone_e164}", "")
            other.phone_e164 = other.claimed_phone_hash = None
            await ctx.session.flush()
    else:
        summary["data"] = exported
    answer = json.dumps({"status": "completed", "summary": summary}, default=str)
    ctx.session.add(
        OutboxEvent(
            id=new_id("evt"), topic=ANSWERS, key=str(data["dsr_id"]), payload=answer.encode()
        )
    )


async def on_companion_task(ctx: Ctx, data: dict[str, Any]) -> None:
    """The browser the business paired in Core finished work for a board ad."""
    if ctx.business is not None:
        await companion.on_event(ctx, data)


async def on_user_deleted(ctx: Ctx, data: dict[str, Any]) -> None:
    await set_tenant(ctx.session, SYSTEM_TENANT)
    user_id = data.get("user_id")
    for member in (
        await ctx.session.scalars(
            select(BusinessMember).where(BusinessMember.resana_user_id == user_id)
        )
    ).all():
        if member.role != "owner":
            member.status = "removed"
            member.agents_delegation_id = None
    await ctx.session.execute(delete(ChannelLink).where(ChannelLink.resana_user_id == user_id))


ROUTES = {
    "core.approval.decided": on_approval_decided,
    "core.job.published": on_job_published,
    "core.entitlement.changed": on_entitlement,
    "core.contact.unsubscribed": on_unsubscribed,
    "core.consent.revoked": on_consent_revoked,
    "core.dsr.requested": on_dsr,
    "core.user.deleted": on_user_deleted,
    "core.companion.task_done": on_companion_task,
    "core.companion.task_failed": on_companion_task,
}
