import base64
import hashlib
import hmac
import json
from datetime import timedelta
from typing import Any

from sqlalchemy import Select, delete, func, or_, select

from niroo_api import schemas
from niroo_api.models import (
    ActivityItem,
    Assessment,
    Candidate,
    CandidateQuestion,
    ConversationMessage,
    DailyCounter,
    Decision,
    Handoff,
    HireProject,
    Interview,
    Note,
    OutboundMessage,
    OutboxEvent,
    PendingAction,
    ScreeningSession,
    ShortlistItem,
    TrackingLink,
)
from niroo_api.runtime import Runtime
from niroo_api.services import approvals, hires, messaging, views
from niroo_api.services.ads import question_out
from niroo_api.services.context import Ctx, get_or_404
from niroo_api.services.search import matches
from niroo_common.ids import new_id
from niroo_common.pagination import Page, decode_cursor, encode_cursor
from niroo_common.platform import PlatformError, PlatformUnavailable
from niroo_common.problems import Problem
from niroo_common.telemetry import business_counter, get_logger
from niroo_domain import plans
from niroo_domain.autonomy import MemberRole, Power
from niroo_domain.messages import owner_message as sign
from niroo_domain.states import (
    CANDIDATE_CLOSED,
    COLLECTING_CANDIDATES,
    CORE_STATUS,
    CandidateStatus,
    InvalidTransition,
    candidate_transition,
)
from niroo_domain.text import (
    clean as clean_text,
)
from niroo_domain.text import (
    display_name,
    hash_phone,
    loose,
    mask_phone,
    normalize_phone,
    similarity,
)

log = get_logger("niroo.api.candidates")
FILE_DELETES = "cv-file-deletes"  # outbox rows: a CV file that could not be deleted yet
ADVANCE_WINDOW = timedelta(minutes=10)
COMPLETED = business_counter(
    "niroo_screenings_completed_total", "Candidate screening conversations completed"
)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def link_token(ctx: Ctx, candidate_id: str, version: int = 0) -> str:
    """The token of a candidate's own page. It stays the same until ``replace_link`` raises the
    version, so giving it out again never breaks a link the person already has."""
    secret = ctx.rt.settings.link_secret.get_secret_value().encode()
    made = f"candidate-link:{candidate_id}:{version}".encode()
    digest = hmac.new(secret, made, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest).decode().rstrip("=")


def page_token(ctx: Ctx, candidate: Candidate) -> str:
    token = link_token(ctx, candidate.id, candidate.link_version)
    candidate.token_hash = token_hash(token)
    return token


def page_url(ctx: Ctx, candidate: Candidate) -> str:
    return f"{ctx.rt.settings.web_url}/c/{page_token(ctx, candidate)}"


async def replace_link(ctx: Ctx, candidate: Candidate) -> bool:
    """A link that leaked stops working at once; the new one goes to the candidate only through
    the channel or number already on their record. False: there is none."""
    candidate.link_version += 1
    url = page_url(ctx, candidate)
    await ctx.session.flush()
    if not candidate.channel_identity_ref and not candidate.phone_e164:
        return False
    await messaging.to_candidate(
        ctx,
        candidate,
        kind="new_link",
        text=f"Your application page has a new link; the old one no longer works: {url}",
        urgent=True,
        sms_fallback=True,
    )
    return True


async def set_status(
    ctx: Ctx, candidate: Candidate, target: CandidateStatus, *, actor_type: str | None = None
) -> None:
    current = CandidateStatus(candidate.status)
    if current is target:
        return
    try:
        candidate_transition(current, target)
    except InvalidTransition as exc:
        raise Problem(
            409, "invalid-state-transition", f"candidate {exc.current} -> {exc.target}"
        ) from exc
    _record_status(ctx, candidate, target, actor_type)


def _record_status(
    ctx: Ctx, candidate: Candidate, target: CandidateStatus, actor_type: str | None
) -> None:
    current = CandidateStatus(candidate.status)
    candidate.status = target.value
    candidate.version += 1
    ctx.emit(
        "niroo.candidate.status_changed",
        candidate.id,
        {
            "hire_id": candidate.hire_id,
            "candidate_id": candidate.id,
            "from": current.value,
            "to": target.value,
            "core_status": CORE_STATUS[target],
            "resana_application_id": candidate.resana_application_id,
            "actor": {
                "type": actor_type or ctx.actor.ledger_kind,
                "id": ctx.actor.id if ctx.actor.human else ctx.actor.kind,
            },
        },
    )


def can_undo_advance(ctx: Ctx, candidate: Candidate, decision: Decision) -> bool:
    return (
        decision.type == "advance"
        and decision.undone_at is None
        and decision.decided_at + ADVANCE_WINDOW > ctx.now
        and decision.from_status == CandidateStatus.SCREENED
        and candidate.status == CandidateStatus.SHORTLISTED
    )


async def restore_advance(ctx: Ctx, decision: Decision) -> Candidate:
    await ctx.session.refresh(decision, with_for_update=True)
    candidate = await ctx.session.get(
        Candidate, decision.candidate_id or "", with_for_update=True, populate_existing=True
    )
    if candidate is None or not can_undo_advance(ctx, candidate, decision):
        raise Problem(409, "invalid-state-transition", "This advance can no longer be undone")
    _record_status(ctx, candidate, CandidateStatus.SCREENED, None)
    decision.undone_at = ctx.now
    return candidate


async def load(ctx: Ctx, candidate_id: str) -> Candidate:
    candidate = await get_or_404(ctx.session, Candidate, candidate_id, label="candidate")
    return candidate


async def list_for_hire(
    ctx: Ctx,
    hire: HireProject,
    *,
    status: str | None,
    band: str | None,
    source: str | None,
    completed: bool | None,
    q: str | None,
    limit: int,
    cursor: str | None,
    display_name_only: bool = False,
) -> Page[schemas.CandidateListItem]:
    stmt: Select[Candidate] = select(Candidate).where(Candidate.hire_id == hire.id)
    if status:
        stmt = stmt.where(Candidate.status.in_(status.split(",")))
    if band:
        stmt = stmt.where(Candidate.band == band)
    if source:
        stmt = stmt.where(Candidate.source == source)
    if completed is not None:
        stmt = stmt.where(
            Candidate.completed_at.is_not(None) if completed else Candidate.completed_at.is_(None)
        )
    if q:
        # Assistant lookups must not reveal private phone or full-name matches.
        phone = None if display_name_only else normalize_phone(q)
        said = matches(Candidate.display_name if display_name_only else Candidate.search_text, q)
        conditions = [said] if said is not None else []
        if phone:
            conditions.append(
                Candidate.phone_hash
                == hash_phone(phone, ctx.rt.settings.phone_pepper.get_secret_value().encode())
            )
        if conditions:
            stmt = stmt.where(or_(*conditions))
    if cursor:
        created_at, row_id = decode_cursor(cursor)
        stmt = stmt.where(
            or_(
                Candidate.created_at < created_at,
                (Candidate.created_at == created_at) & (Candidate.id < row_id),
            )
        )
    rows = (
        await ctx.session.scalars(
            stmt.order_by(Candidate.created_at.desc(), Candidate.id.desc()).limit(limit + 1)
        )
    ).all()
    next_cursor = (
        encode_cursor(rows[limit - 1].created_at, rows[limit - 1].id) if len(rows) > limit else None
    )
    return Page(items=[views.candidate_item(c) for c in rows[:limit]], next_cursor=next_cursor)


async def detail(ctx: Ctx, candidate: Candidate) -> schemas.CandidateDetail:
    session = await ctx.session.scalar(
        select(ScreeningSession).where(ScreeningSession.candidate_id == candidate.id)
    )
    hire = await hires.load(ctx, candidate.hire_id)
    ad = await hires.live_ad(ctx, hire.id) or await hires.latest_ad(ctx, hire.id)
    question_text = {q["key"]: q["text"] for q in (ad.screening_questions if ad else [])}
    answers = [
        schemas.AnswerOut(
            question_id=a["question_id"],
            question=question_text.get(a["question_id"], a["question_id"]),
            text=a.get("text", ""),
            display=a.get("display"),
            from_voice=bool(a.get("from_voice")),
            at=a.get("at"),
        )
        for a in (session.answers if session else [])
    ]
    asm = await ctx.session.scalar(
        select(Assessment)
        .where(Assessment.candidate_id == candidate.id)
        .order_by(Assessment.created_at.desc())
        .limit(1)
    )
    assessment = (
        schemas.AssessmentOut(
            criteria=[schemas.CriterionOut(**c) for c in asm.criteria],
            match_score=asm.match_score,
            band=asm.band,
            concerns=asm.concerns,
            reasons=asm.reasons,
            model_version=asm.model_version,
            prompt_version=asm.prompt_version,
            created_at=asm.created_at,
        )
        if asm
        else None
    )
    notes = (
        await ctx.session.scalars(
            select(Note).where(Note.candidate_id == candidate.id).order_by(Note.created_at.desc())
        )
    ).all()
    interviews = (
        await ctx.session.scalars(
            select(Interview)
            .where(Interview.candidate_id == candidate.id)
            .order_by(Interview.created_at.desc())
        )
    ).all()
    questions = (
        await ctx.session.scalars(
            select(CandidateQuestion).where(CandidateQuestion.candidate_id == candidate.id)
        )
    ).all()
    handoffs = (
        await ctx.session.scalars(select(Handoff).where(Handoff.candidate_id == candidate.id))
    ).all()
    decision = await ctx.session.scalar(
        select(Decision)
        .where(Decision.candidate_id == candidate.id, Decision.undone_at.is_(None))
        .order_by(Decision.decided_at.desc())
        .limit(1)
    )
    timeline = (
        (
            await ctx.session.scalars(
                select(ActivityItem)
                .where(
                    ActivityItem.hire_id == hire.id,
                    ActivityItem.summary.contains(candidate.display_name),
                )
                .order_by(ActivityItem.at.desc())
                .limit(20)
            )
        ).all()
        if candidate.display_name
        else []
    )
    phone = None
    if candidate.phone_e164:
        phone = (
            candidate.phone_e164 if ctx.role in {MemberRole.OWNER, MemberRole.DELEGATE} else None
        )
    return schemas.CandidateDetail(
        id=candidate.id,
        hire_id=candidate.hire_id,
        full_name=candidate.full_name,
        display_name=candidate.display_name,
        phone=phone,
        status=candidate.status,
        band=candidate.band,
        score=candidate.score,
        source=candidate.source,
        channel=candidate.channel,
        added_by=candidate.added_by,
        consent_at=candidate.consent_at,
        completed_at=candidate.completed_at,
        created_at=candidate.created_at,
        session_state=session.state if session else None,
        answers=answers,
        assessment=assessment,
        assessment_pending=candidate.assessment_pending,
        cv={
            "file_id": candidate.cv_file_key,
            "name": candidate.cv_file_name,
            "parsed": candidate.extraction or {},
        }
        if candidate.cv_file_key
        else None,
        notes=[
            schemas.NoteOut(
                id=n.id, author_name=n.author_name, body=n.body, created_at=n.created_at
            )
            for n in notes
        ],
        timeline=[
            schemas.TimelineItem(kind=t.kind, summary=t.summary, actor=t.actor, at=t.at)
            for t in timeline
        ],
        interviews=[views.interview_out(i, candidate.display_name) for i in interviews],
        questions=[question_out(q, candidate.display_name) for q in questions],
        handoffs=[
            {
                "id": h.id,
                "kind": h.kind,
                "message": h.message,
                "status": h.status,
                "answer": h.answer,
                "created_at": h.created_at,
            }
            for h in handoffs
        ],
        decision={
            "id": decision.id,
            "type": decision.type,
            "decided_by": decision.decided_by_name,
            "decided_at": decision.decided_at,
            "undoable_until": decision.decided_at + ADVANCE_WINDOW
            if decision.decided_by == ctx.actor.id and can_undo_advance(ctx, candidate, decision)
            else None,
        }
        if decision
        else None,
    )


async def transcript(ctx: Ctx, candidate: Candidate) -> list[schemas.TranscriptItem]:
    rows = (
        await ctx.session.scalars(
            select(ConversationMessage)
            .where(ConversationMessage.candidate_id == candidate.id)
            .order_by(ConversationMessage.created_at)
        )
    ).all()
    return [
        schemas.TranscriptItem(
            direction=r.direction, text=r.text, from_voice=r.from_voice, at=r.created_at
        )
        for r in rows
    ]


def _identity(name: str, phone: str | None, pepper: str) -> dict[str, Any]:
    e164 = normalize_phone(phone) if phone else None
    clean = clean_text(name)[:120]
    return {
        "full_name": clean,
        "display_name": display_name(clean),
        "search_text": loose(clean) + (f" {e164}" if e164 else ""),
        "phone_e164": e164,
        "phone_hash": hash_phone(e164, pepper.encode()) if e164 else None,
    }


async def ensure_can_collect(ctx: Ctx, hire: HireProject) -> None:
    if hires.drafting(hire):
        raise Problem(409, "ad-not-approved")
    if hire.state not in {s.value for s in COLLECTING_CANDIDATES}:
        raise Problem(409, "hire-not-active", state=hire.state)
    total = await ctx.session.scalar(
        select(func.count()).select_from(Candidate).where(Candidate.hire_id == hire.id)
    )
    if not plans.can_collect(int(total or 0)):
        raise Problem(402, "candidate-cap-reached")


async def create_candidate(
    ctx: Ctx,
    hire: HireProject,
    *,
    name: str,
    phone: str | None,
    channel: str,
    source: str,
    added_by: str,
    identity_ref: str | None = None,
    link: TrackingLink | None = None,
    phone_unproven: bool = False,
) -> tuple[Candidate, bool, str]:
    """``phone_unproven``: anyone could have typed this number, so an applicant who already has it
    is neither found nor changed. The new applicant gets a record of their own."""
    pepper = ctx.rt.settings.phone_pepper.get_secret_value()
    ident = (
        _identity(name, phone, pepper)
        if name
        else {
            "full_name": "",
            "display_name": "",
            "search_text": "",
            "phone_e164": None,
            "phone_hash": None,
        }
    )
    existing, claimed, asked = None, None, ident["phone_hash"]
    if ident["phone_hash"]:
        existing = await ctx.session.scalar(
            select(Candidate).where(
                Candidate.hire_id == hire.id, Candidate.phone_hash == ident["phone_hash"]
            )
        )
    if existing is not None and phone_unproven:
        existing, claimed, ident["phone_hash"] = None, asked, None
    if existing is None and identity_ref:
        existing = await ctx.session.scalar(
            select(Candidate).where(
                Candidate.hire_id == hire.id, Candidate.channel_identity_ref == identity_ref
            )
        )
    expiry = (hire.expires_at or ctx.now + timedelta(days=60)) + timedelta(days=30)
    if existing is not None:
        existing.token_expires_at = expiry
        return existing, True, page_token(ctx, existing)
    await ensure_can_collect(ctx, hire)
    ordinal = (
        int(
            await ctx.session.scalar(
                select(func.count()).select_from(Candidate).where(Candidate.hire_id == hire.id)
            )
            or 0
        )
        + 1
    )
    candidate_id = new_id("cand")
    token = link_token(ctx, candidate_id)
    candidate = Candidate(
        id=candidate_id,
        tenant_id=ctx.tenant,
        hire_id=hire.id,
        ordinal=ordinal,
        channel=channel,
        channel_identity_ref=identity_ref,
        source=source,
        tracking_link_id=link.id if link else None,
        added_by=added_by,
        token_hash=token_hash(token),
        token_expires_at=expiry,
        claimed_phone_hash=claimed,
        **ident,
    )
    candidate.conversation_ref = f"cand:{candidate.id}"
    ctx.session.add(candidate)
    ctx.session.add(
        ScreeningSession(
            id=new_id("ses"),
            tenant_id=ctx.tenant,
            candidate_id=candidate.id,
            channel=channel,
            step="consent",
        )
    )
    if link is not None:
        link.starts += 1
    await ctx.session.flush()
    if claimed:
        note_same_phone(ctx, candidate)
    return candidate, False, token


def note_same_phone(ctx: Ctx, candidate: Candidate) -> None:
    """Only the owner's side sees this; the applicant is told nothing."""
    ctx.session.add(
        Note(
            id=new_id("note"),
            tenant_id=ctx.tenant,
            candidate_id=candidate.id,
            author_id="niroo",
            author_name="Niroo",
            body="Another applicant for this job gave the same phone number. Niroo keeps the two "
            "apart, because nobody has proved whose number it is.",
        )
    )


async def add_manual(
    ctx: Ctx, hire: HireProject, body: schemas.CandidateCreate
) -> schemas.CandidateCreateOut:
    ctx.require_power(Power.PROJECT)
    if normalize_phone(body.phone) is None:
        raise Problem(422, "validation-error", "That mobile number isn't valid", field="phone")
    candidate, resumed, _ = await create_candidate(
        ctx,
        hire,
        name=body.name,
        phone=body.phone,
        channel="sms",
        source="manual",
        added_by="owner",
    )
    pa_id = None
    if body.send_link and not resumed:
        link = await hires.primary_link(ctx, hire)
        pa = await approvals.open_action(
            ctx,
            action="sms_link",
            hire_id=hire.id,
            summary=f"Text the chat link to {candidate.display_name} ({mask_phone(candidate.phone_e164 or '')})",
            payload={"candidate_id": candidate.id, "link_code": link.code},
            supersede=False,
            exclusive=False,
        )
        pa_id = pa.id
    await ctx.log(
        "candidate_added", f"Candidate added by hand: {candidate.display_name}", hire_id=hire.id
    )
    return schemas.CandidateCreateOut(
        candidate=views.candidate_item(candidate), pending_action_id=pa_id
    )


@approvals.executor("sms_link")
async def execute_sms_link(ctx: Ctx, pa: PendingAction) -> None:
    candidate = await load(ctx, pa.payload["candidate_id"])
    hire = await hires.load(ctx, candidate.hire_id)
    count = await ctx.bump(hire.id, "sms_link")
    if count > 20:
        raise Problem(
            429,
            "rate-limited",
            "This project has reached its limit of 20 link texts a day.",
            retry_after=3600,
        )
    url = page_url(ctx, candidate)  # their own page: the number was given by the owner
    greeting = f"Hi {candidate.full_name.split()[0]}," if candidate.full_name else "Hi,"
    text = f"{greeting} {ctx.biz.name} would love to hear from you about “{hire.role_title}”. It's a 3-minute chat: {url}"
    await messaging.to_candidate(
        ctx, candidate, kind="sms_link", text=" ".join(text.split()), urgent=True, sms_fallback=True
    )


async def add_note(ctx: Ctx, candidate: Candidate, body: str) -> Note:
    ctx.require_power(None)
    note = Note(
        id=new_id("note"),
        tenant_id=ctx.tenant,
        candidate_id=candidate.id,
        author_id=ctx.actor.id,
        author_name=ctx.actor.name,
        body=body,
    )
    ctx.session.add(note)
    await ctx.session.flush()
    return note


async def owner_message(ctx: Ctx, candidate: Candidate, text: str) -> OutboundMessage | None:
    if not ctx.actor.human:
        raise Problem(403, "requires-human", "Free-form messages are sent by the owner in person.")
    ctx.require_power(Power.MESSAGE)
    message = await messaging.to_candidate(
        ctx,
        candidate,
        kind="owner_message",
        text=sign(ctx.actor.name or ctx.biz.owner_name, text),
        urgent=True,
    )
    await ctx.log(
        "owner_message", f"Free-form message to {candidate.display_name}", hire_id=candidate.hire_id
    )
    return message


async def export(ctx: Ctx, candidate: Candidate) -> dict[str, Any]:
    """What Niroo keeps about a person, for the person."""
    session = await session_of(ctx, candidate)
    return {
        "name": candidate.full_name,
        "phone": candidate.phone_e164,
        "status": candidate.status,
        "answers": session.answers,
        "messages": [t.model_dump(mode="json") for t in await transcript(ctx, candidate)],
    }


async def delete_file(rt: Runtime, key: str, business: str) -> None:
    await rt.sourcing.call(
        "DELETE", f"/internal/v1/files/{key}", headers={"x-niroo-business": business}
    )


async def erase(ctx: Ctx, candidate: Candidate, *, reason: str) -> dict[str, Any]:
    files = [candidate.cv_file_key] if candidate.cv_file_key else []
    for key in files:
        try:
            await delete_file(ctx.rt, key, candidate.tenant_id)
        except (PlatformError, PlatformUnavailable) as exc:
            log.warning("candidate.file_not_deleted", file=key, error=type(exc).__name__)
            wanted = json.dumps({"key": key, "business": candidate.tenant_id}).encode()
            ctx.session.add(
                OutboxEvent(
                    id=new_id("evt"), topic=FILE_DELETES, key=candidate.tenant_id, payload=wanted
                )
            )
    await ctx.lock_allowance()
    await ctx.session.refresh(candidate, ["band"], with_for_update=True)
    for model in (
        ConversationMessage,
        Assessment,
        CandidateQuestion,
        Handoff,
        Note,
        ShortlistItem,
        OutboundMessage,
    ):
        await ctx.session.execute(delete(model).where(model.candidate_id == candidate.id))
    await ctx.session.execute(delete(Interview).where(Interview.candidate_id == candidate.id))
    await ctx.session.execute(
        delete(ScreeningSession).where(ScreeningSession.candidate_id == candidate.id)
    )
    for decision in (
        await ctx.session.scalars(select(Decision).where(Decision.candidate_id == candidate.id))
    ).all():
        decision.candidate_id = None
    hire_id = candidate.hire_id
    if candidate.band is not None:
        await ctx.bump(hire_id, "retired_screenings")
    await ctx.session.delete(candidate)
    await ctx.session.flush()
    await ctx.log(
        "candidate_erased",
        "A candidate's data was deleted at "
        + ("their own request" if reason == "candidate" else "the owner's request"),
        hire_id=hire_id,
    )
    return {"erased": True, "files": files}


async def record_message(
    ctx: Ctx, candidate: Candidate, direction: str, text: str, *, from_voice: bool = False
) -> None:
    ctx.session.add(
        ConversationMessage(
            id=new_id("msg"),
            tenant_id=ctx.tenant,
            candidate_id=candidate.id,
            direction=direction,
            text=text[:4000],
            from_voice=from_voice,
        )
    )
    if direction == "in":
        candidate.last_message_at = ctx.now


async def session_of(ctx: Ctx, candidate: Candidate) -> ScreeningSession:
    session = await ctx.session.scalar(
        select(ScreeningSession).where(ScreeningSession.candidate_id == candidate.id)
    )
    if session is None:
        session = ScreeningSession(
            id=new_id("ses"),
            tenant_id=ctx.tenant,
            candidate_id=candidate.id,
            channel=candidate.channel,
            step="consent",
        )
        ctx.session.add(session)
        await ctx.session.flush()
    return session


async def consent(ctx: Ctx, candidate: Candidate, granted: bool) -> ScreeningSession:
    session = await session_of(ctx, candidate)
    if granted and candidate.consent_at is None:
        candidate.consent_at = ctx.now
        session.consent_at = ctx.now
        session.step = "name" if not candidate.full_name else "questions"
        candidate.consent_ref = f"niroo:{new_id('cns')}"
        if ctx.rt.settings.resana and candidate.phone_e164 and not candidate.claimed_phone_hash:
            try:
                grant = await ctx.rt.platform.grant(
                    candidate_id=candidate.id,
                    phone=candidate.phone_e164,
                    purpose="niroo.screening",
                    tenant=ctx.biz.resana_org_id or ctx.tenant,
                )
                candidate.consent_ref = str(grant.get("id", "")) or candidate.consent_ref
            except PlatformError, PlatformUnavailable:
                log.warning("consent.core_grant_failed", candidate_id=candidate.id)
    elif not granted:
        session.step = "facts_only"
    return session


async def set_name(ctx: Ctx, candidate: Candidate, name: str, phone: str | None) -> None:
    ident = _identity(
        name, phone or candidate.phone_e164, ctx.rt.settings.phone_pepper.get_secret_value()
    )
    if ident["phone_hash"] and ident["phone_hash"] != candidate.phone_hash:
        clash = await ctx.session.scalar(
            select(Candidate).where(
                Candidate.hire_id == candidate.hire_id,
                Candidate.phone_hash == ident["phone_hash"],
                Candidate.id != candidate.id,
            )
        )
        if clash is not None:
            if candidate.claimed_phone_hash != ident["phone_hash"]:
                note_same_phone(ctx, candidate)
            candidate.claimed_phone_hash = ident["phone_hash"]
            candidate.phone_hash = ident["phone_hash"] = None
        else:
            candidate.claimed_phone_hash = None
    for key, value in ident.items():
        if value is not None or key not in {"phone_e164", "phone_hash"}:
            setattr(candidate, key, value)
    session = await session_of(ctx, candidate)
    if session.step == "name":
        session.step = "questions"


async def record_answer(ctx: Ctx, candidate: Candidate, answer: dict[str, Any]) -> ScreeningSession:
    session = await session_of(ctx, candidate)
    if session.state != "started":
        raise Problem(409, "invalid-state-transition", "session is not active", state=session.state)
    if candidate.status == CandidateStatus.NEW:
        await set_status(ctx, candidate, CandidateStatus.SCREENING, actor_type="candidate")
    answers = [a for a in session.answers if a.get("question_id") != answer["question_id"]]
    answers.append({**answer, "at": ctx.now.isoformat()})
    session.answers = answers
    if answer.get("advance", True):
        session.current_index = len(answers)
    if answer.get("followed_up"):
        session.followed_up = [*session.followed_up, answer["question_id"]]
    return session


async def complete(ctx: Ctx, candidate: Candidate) -> ScreeningSession:
    session = await session_of(ctx, candidate)
    if session.state == "completed":
        return session
    session.state = "completed"
    session.step = "done"
    session.completed_at = ctx.now
    candidate.completed_at = ctx.now
    if candidate.status == CandidateStatus.NEW:
        await set_status(ctx, candidate, CandidateStatus.SCREENING, actor_type="candidate")
    await set_status(ctx, candidate, CandidateStatus.SCREENED, actor_type="candidate")
    if candidate.tracking_link_id:
        link = await ctx.session.get(TrackingLink, candidate.tracking_link_id)
        if link is not None:
            link.completions += 1
    hire = await hires.load(ctx, candidate.hire_id)
    await hires.advance_on_completion(ctx, hire)
    ctx.emit(
        "niroo.int.session.completed",
        candidate.id,
        {"hire_id": hire.id, "candidate_id": candidate.id},
    )
    await messaging.to_candidate(
        ctx, candidate, kind="ack", text=await messaging.render(ctx, "ack", candidate, hire)
    )
    await ctx.log(
        "screening_completed",
        f"{candidate.display_name or 'A candidate'} finished the chat",
        hire_id=hire.id,
    )
    COMPLETED.inc()
    return session


async def withdraw(ctx: Ctx, candidate: Candidate) -> None:
    if candidate.status in {s.value for s in CANDIDATE_CLOSED}:
        return
    if candidate.status == CandidateStatus.INTERVIEWED:
        raise Problem(409, "invalid-state-transition", "after the interview, ask the owner")
    await set_status(ctx, candidate, CandidateStatus.WITHDRAWN, actor_type="candidate")
    for interview in (
        await ctx.session.scalars(
            select(Interview).where(
                Interview.candidate_id == candidate.id,
                Interview.status.in_(["proposed", "scheduled", "confirmed"]),
            )
        )
    ).all():
        interview.status = "cancelled"
    session = await session_of(ctx, candidate)
    if session.state == "started":
        session.state = "abandoned"
    hire = await hires.load(ctx, candidate.hire_id)
    await messaging.to_owner(
        ctx,
        kind="candidate_withdrew",
        text=f"{candidate.display_name or 'A candidate'} withdrew from “{hire.role_title}”.",
        hire_id=hire.id,
    )
    await ctx.log(
        "candidate_withdrew",
        f"{candidate.display_name or 'A candidate'} withdrew",
        hire_id=hire.id,
        actor=ctx.actor,
    )


async def handoff(
    ctx: Ctx, candidate: Candidate, *, message: str, kind: str = "human_contact"
) -> Handoff:
    hire = await hires.load(ctx, candidate.hire_id)
    item = Handoff(
        id=new_id("ho"),
        tenant_id=ctx.tenant,
        hire_id=hire.id,
        candidate_id=candidate.id,
        kind=kind,
        message=message[:2000],
    )
    ctx.session.add(item)
    session = await session_of(ctx, candidate)
    session.handoff_requested = True
    await ctx.session.flush()
    title = (
        "Human review requested"
        if kind == "decision_review"
        else "A candidate wants to talk to you directly"
    )
    await messaging.to_owner(
        ctx,
        kind="handoff",
        text=f"{title}: {candidate.display_name or 'a candidate'} ({hire.role_title})\n“{message[:300]}”",
        hire_id=hire.id,
        buttons=[
            [
                {"text": "Reply", "data": f"ho:{item.id}"},
                {"text": "Profile", "url": f"{ctx.rt.settings.web_url}/candidates/{candidate.id}"},
            ]
        ],
        urgent=True,
    )
    await ctx.log(
        "handoff", f"{candidate.display_name or 'A candidate'} asked for a human", hire_id=hire.id
    )
    return item


async def answer_handoff(ctx: Ctx, item: Handoff, text: str) -> Handoff:
    if not ctx.actor.human and ctx.actor.kind != "service":
        raise Problem(403, "requires-human")
    candidate = await load(ctx, item.candidate_id)
    item.status = "answered"
    item.answer = text
    item.answered_at = ctx.now
    await messaging.to_candidate(
        ctx,
        candidate,
        kind="owner_message",
        text=sign(ctx.actor.name or ctx.biz.owner_name, text),
        urgent=True,
    )
    return item


async def ask_owner(ctx: Ctx, candidate: Candidate, text: str) -> CandidateQuestion:
    pending = (
        await ctx.session.scalars(
            select(CandidateQuestion).where(
                CandidateQuestion.hire_id == candidate.hire_id,
                CandidateQuestion.status == "pending_owner",
            )
        )
    ).all()
    for q in pending:
        if similarity(q.text, text) >= 0.5:
            q.asked_count += 1
            if q.candidate_id != candidate.id:
                clone = CandidateQuestion(
                    id=new_id("cq"),
                    tenant_id=ctx.tenant,
                    hire_id=candidate.hire_id,
                    candidate_id=candidate.id,
                    text=text[:500],
                )
                ctx.session.add(clone)
                await ctx.session.flush()
                return clone
            return q
    question = CandidateQuestion(
        id=new_id("cq"),
        tenant_id=ctx.tenant,
        hire_id=candidate.hire_id,
        candidate_id=candidate.id,
        text=text[:500],
    )
    ctx.session.add(question)
    await ctx.session.flush()
    hire = await hires.load(ctx, candidate.hire_id)
    await messaging.to_owner(
        ctx,
        kind="candidate_question",
        text=f"A candidate asked something about “{hire.role_title}” that the ad doesn't answer:\n“{text[:300]}”",
        hire_id=hire.id,
        buttons=[[{"text": "Answer", "data": f"cq:{question.id}"}]],
        urgent=True,
    )
    return question


async def save_assessment(ctx: Ctx, candidate: Candidate, data: dict[str, Any]) -> Assessment:
    if not await assessment_allowed(ctx, candidate):
        raise Problem(402, "project-credit-required", "This project has no screening slots left.")
    row = Assessment(
        id=new_id("asm"),
        tenant_id=ctx.tenant,
        candidate_id=candidate.id,
        hire_id=candidate.hire_id,
        criteria=data["criteria"],
        reasons=data.get("reasons", []),
        concerns=data.get("concerns", []),
        match_score=float(data["match_score"]),
        band=data["band"],
        model_version=data["model_version"],
        prompt_version=data["prompt_version"],
    )
    ctx.session.add(row)
    candidate.band = row.band
    candidate.score = row.match_score
    candidate.assessment_pending = False
    candidate.assessment_reserved_until = None
    await ctx.session.flush()
    return row


async def assessment_allowed(ctx: Ctx, candidate: Candidate) -> bool:
    """Claim one screening slot per person. A stopped worker cannot hold it indefinitely."""
    await ctx.lock_allowance()
    await ctx.session.refresh(
        candidate, ["band", "assessment_reserved_until"], with_for_update=True
    )
    if candidate.band is not None:
        return True
    hire = await hires.load(ctx, candidate.hire_id)
    kind = await hires.credit_kind(ctx, hire)
    in_use = await ctx.session.scalar(
        select(func.count())
        .select_from(Candidate)
        .where(
            Candidate.hire_id == hire.id,
            Candidate.id != candidate.id,
            or_(Candidate.band.is_not(None), Candidate.assessment_reserved_until > ctx.now),
        )
    )
    retired = await ctx.session.scalar(
        select(func.sum(DailyCounter.count)).where(
            DailyCounter.scope_id == hire.id, DailyCounter.kind == "retired_screenings"
        )
    )
    allowed = plans.can_assess(kind, int(in_use or 0) + int(retired or 0))
    if allowed:
        candidate.assessment_reserved_until = ctx.now + timedelta(minutes=5)
    return allowed


async def by_token(ctx: Ctx, token: str) -> Candidate:
    given = token_hash(token)
    candidate = await ctx.session.scalar(select(Candidate).where(Candidate.token_hash == given))
    if (
        candidate is None
        or not hmac.compare_digest(candidate.token_hash or "", given)
        or (candidate.token_expires_at is not None and candidate.token_expires_at < ctx.now)
    ):
        raise Problem(410, "candidate-link-expired")
    return candidate


async def pending_reject_count(ctx: Ctx, hire_id: str) -> int:
    value = await ctx.session.scalar(
        select(func.count())
        .select_from(Candidate)
        .where(
            Candidate.hire_id == hire_id,
            Candidate.status.in_(
                ["screening", "screened", "shortlisted", "interview_scheduled", "interviewed"]
            ),
        )
    )
    return int(value or 0)
