from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from niroo_api import schemas
from niroo_api.models import (
    AutonomySetting,
    Availability,
    Candidate,
    HireProject,
    Interview,
    PendingAction,
    Shortlist,
    ShortlistItem,
)
from niroo_api.services import approvals, candidates, hires, messaging, views
from niroo_api.services.context import Ctx, check_if_match, get_or_404
from niroo_common.ids import new_id
from niroo_common.problems import Problem
from niroo_domain import scheduling
from niroo_domain.autonomy import (
    Action,
    AutonomySettings,
    Decision,
    PolicyDecision,
    Power,
    Profile,
    Usage,
    decide,
)
from niroo_domain.jalali import default_holidays, format_datetime
from niroo_domain.scheduling import Slot
from niroo_domain.states import (
    INTERVIEW_BOOKED,
    CandidateStatus,
    HireState,
    InterviewStatus,
    InvalidTransition,
    interview_transition,
)
from niroo_domain.timeparse import Availability as Avail
from niroo_domain.timeparse import WeeklySlot

KIND_LABELS = {
    "in_person": "an in-person interview",
    "phone": "a phone interview",
    "video": "a video interview",
}


def move(interview: Interview, target: InterviewStatus) -> None:
    try:
        interview_transition(InterviewStatus(interview.status), target)
    except InvalidTransition as exc:
        raise Problem(
            409, "invalid-state-transition", f"interview {exc.current} -> {exc.target}"
        ) from exc
    interview.status = target.value
    interview.version += 1


async def availability(ctx: Ctx) -> tuple[Availability | None, Avail]:
    row = await ctx.session.get(Availability, ctx.tenant)
    if row is None:
        return None, Avail()
    slots = [WeeklySlot(s["weekday"], s["start"], s["end"]) for s in row.weekly_slots]
    exceptions = [
        datetime.fromisoformat(d).date() if isinstance(d, str) else d for d in row.exceptions
    ]
    return row, Avail(slots, exceptions)


async def busy(ctx: Ctx, *, exclude: str | None = None) -> list[Slot]:
    rows = (
        await ctx.session.scalars(
            select(Interview).where(
                Interview.business_id == ctx.tenant,
                Interview.status.in_([s.value for s in INTERVIEW_BOOKED]),
                Interview.starts_at.is_not(None),
            )
        )
    ).all()
    return [
        Slot(r.starts_at, r.ends_at) for r in rows if r.id != exclude and r.starts_at and r.ends_at
    ]


async def _candidates_to_invite(
    ctx: Ctx, hire: HireProject, ids: list[str] | None
) -> list[Candidate]:
    if ids:
        rows = [await candidates.load(ctx, cid) for cid in ids]
    else:
        latest = await ctx.session.scalar(
            select(Shortlist)
            .where(Shortlist.hire_id == hire.id)
            .order_by(Shortlist.generated_at.desc())
            .limit(1)
        )
        if latest is None:
            raise Problem(409, "invalid-state-transition", "no shortlist yet")
        chosen = (
            await ctx.session.scalars(
                select(ShortlistItem).where(
                    ShortlistItem.shortlist_id == latest.id,
                    ShortlistItem.owner_choice == "interview",
                )
            )
        ).all()
        rows = [await candidates.load(ctx, item.candidate_id) for item in chosen]
    open_ids = {
        r.candidate_id
        for r in (
            await ctx.session.scalars(
                select(Interview).where(
                    Interview.hire_id == hire.id,
                    Interview.status.in_(["proposed", "scheduled", "confirmed"]),
                )
            )
        ).all()
    }
    eligible = [
        c
        for c in rows
        if c.hire_id == hire.id and c.status == CandidateStatus.SHORTLISTED and c.id not in open_ids
    ]
    if not eligible:
        raise Problem(
            409,
            "invalid-state-transition",
            "Nobody has been picked for an interview yet; tap “Interview” on the shortlist first.",
        )
    return eligible


async def propose(ctx: Ctx, hire: HireProject, body: schemas.ProposeIn) -> schemas.ProposeOut:
    ctx.require_power(None)
    hires.ensure_active(hire)
    row, avail = await availability(ctx)
    if row is None or avail.empty:
        raise Problem(
            409,
            "availability-required",
            "First tell me which days and hours you're free for interviews (for example “Saturday and Sunday, 4 to 7 pm”).",
        )
    people = await _candidates_to_invite(ctx, hire, body.candidate_ids)
    proposals = scheduling.propose(
        avail,
        candidates=len(people),
        now=ctx.now,
        busy=await busy(ctx),
        holidays=default_holidays(ctx.now.date()),
        duration=row.session_minutes,
        gap=row.gap_minutes,
    )
    if not any(proposals):
        raise Problem(
            409,
            "slot-unavailable",
            "There's no free time left in your interview hours over the next two weeks.",
        )
    place = body.place or (ctx.biz.address if body.kind == "in_person" else None)
    items = [
        {
            "candidate_id": c.id,
            "display_name": c.display_name,
            "slots": [{**s.to_dict(), "label": s.label()} for s in slots],
        }
        for c, slots in zip(people, proposals, strict=True)
    ]
    invite_text = await messaging.render(ctx, "invite", None, hire)
    payload = {
        "candidates": items,
        "kind": body.kind,
        "place": place,
        "meeting_url": body.meeting_url,
        "invite_text": invite_text,
    }
    pa = await approvals.open_action(
        ctx,
        action="invite_batch",
        hire_id=hire.id,
        summary=f"Invite {views.plural(len(items), 'person', 'people')} to {KIND_LABELS[body.kind]} for “{hire.role_title}”",
        payload=payload,
        supersede=False,
        exclusive=False,
    )
    auto = await _autonomy(ctx, hire)
    if auto.decision is Decision.ALLOW:
        pa.status = "approved"
        pa.decided_by = "agent"
        await approvals.execute(ctx, pa)
    return schemas.ProposeOut(
        pending_action_id=pa.id,
        approval_id=(pa.approval_request_id or pa.id) if pa.status == "pending" else None,
        proposals=[
            schemas.ProposalOut(
                candidate_id=i["candidate_id"], display_name=i["display_name"], slots=i["slots"]
            )
            for i in items
        ],
        invite_text=invite_text,
    )


async def _autonomy(ctx: Ctx, hire: HireProject) -> PolicyDecision:
    row = await ctx.session.get(AutonomySetting, ctx.tenant)
    if row is None:
        return decide(Action.INVITE, AutonomySettings())
    settings = AutonomySettings(
        profile=Profile(row.profile),
        auto_actions=frozenset(
            Action(a) for a in row.auto_actions if a in {x.value for x in Action}
        ),
    )
    used = Usage(invites=await ctx.counter(hire.id, "invites"))
    return decide(Action.INVITE, settings, used)


@approvals.executor("invite_batch")
async def execute_invites(ctx: Ctx, pa: PendingAction) -> None:
    hire = await hires.load(ctx, pa.hire_id or "")
    hires.ensure_active(hire)
    payload = {**pa.payload, **(pa.payload.get("edits") or {})}
    sent = 0
    for item in payload["candidates"]:
        candidate = await candidates.load(ctx, item["candidate_id"])
        if candidate.status != CandidateStatus.SHORTLISTED:
            continue
        interview = Interview(
            id=new_id("int"),
            tenant_id=ctx.tenant,
            business_id=ctx.tenant,
            hire_id=hire.id,
            candidate_id=candidate.id,
            kind=payload.get("kind", "in_person"),
            place=payload.get("place"),
            meeting_url=payload.get("meeting_url"),
            status=InterviewStatus.PROPOSED.value,
            proposed_slots=[
                {"starts_at": s["starts_at"], "ends_at": s["ends_at"]} for s in item["slots"]
            ],
            proposed_at=ctx.now,
        )
        ctx.session.add(interview)
        await ctx.session.flush()
        await send_invite(ctx, hire, candidate, interview)
        await ctx.bump(hire.id, "invites")
        sent += 1
    if hire.state == HireState.SHORTLIST_READY and sent:
        hires.transition(hire, HireState.INTERVIEWING)
    await ctx.log(
        "invites_sent",
        f"Interview invitations sent to {views.plural(sent, 'person', 'people')}",
        hire_id=hire.id,
        approval_ref=pa.id,
    )


async def send_invite(
    ctx: Ctx, hire: HireProject, candidate: Candidate, interview: Interview
) -> None:
    text = await messaging.render(ctx, "invite", candidate, hire)
    lines = [text]
    buttons = []
    for index, slot in enumerate(interview.proposed_slots):
        label = format_datetime(datetime.fromisoformat(slot["starts_at"]))
        lines.append(f"{index + 1}) {label}")
        buttons.append([{"text": label, "data": f"pick:{interview.id}:{index}"}])
    lines.append(
        "This is an in-person interview; you'll get the exact address once you pick a time."
        if interview.kind == "in_person"
        else f"This is {KIND_LABELS.get(interview.kind, 'an interview')}; you'll get the details once you pick a time."
    )
    await messaging.to_candidate(
        ctx,
        candidate,
        kind="invite",
        text="\n".join(lines),
        buttons=buttons,
        urgent=True,
        sms_fallback=True,
    )


async def load(ctx: Ctx, interview_id: str) -> Interview:
    interview = await get_or_404(ctx.session, Interview, interview_id, label="interview")
    return interview


async def pick(ctx: Ctx, interview: Interview, slot_index: int) -> Interview:
    if (
        interview.status not in {"proposed", "scheduled", "confirmed"}
        or not interview.proposed_slots
    ):
        raise Problem(
            409, "invalid-state-transition", "no time to pick", current_status=interview.status
        )
    if slot_index >= len(interview.proposed_slots):
        raise Problem(422, "validation-error", "slot_index out of range")
    slot = Slot.from_dict(interview.proposed_slots[slot_index])
    if slot.start < ctx.now + timedelta(minutes=30):
        raise Problem(409, "slot-unavailable", "This time has already passed")
    if any(slot.overlaps(b) for b in await busy(ctx, exclude=interview.id)):
        interview.proposed_slots = [
            s for i, s in enumerate(interview.proposed_slots) if i != slot_index
        ]
        raise Problem(409, "slot-unavailable", remaining=len(interview.proposed_slots))
    candidate = await candidates.load(ctx, interview.candidate_id)
    hire = await hires.load(ctx, interview.hire_id)
    rescheduling = interview.status in {"scheduled", "confirmed"}
    move(interview, InterviewStatus.SCHEDULED)
    interview.starts_at = slot.start
    interview.ends_at = slot.end
    interview.proposed_slots = []
    interview.reminders = [
        t.isoformat() for t in scheduling.reminder_times(slot.start, now=ctx.now)
    ]
    try:
        async with ctx.session.begin_nested():
            await ctx.session.flush()
    except IntegrityError as exc:
        raise Problem(409, "slot-unavailable") from exc
    if candidate.status == CandidateStatus.SHORTLISTED:
        await candidates.set_status(
            ctx, candidate, CandidateStatus.INTERVIEW_SCHEDULED, actor_type="candidate"
        )
    for other in (
        await ctx.session.scalars(
            select(Interview).where(
                Interview.business_id == ctx.tenant,
                Interview.status == "proposed",
                Interview.id != interview.id,
            )
        )
    ).all():
        kept = [s for s in other.proposed_slots if not Slot.from_dict(s).overlaps(slot)]
        if len(kept) != len(other.proposed_slots):
            other.proposed_slots = kept
    when = format_datetime(slot.start)
    place = interview.place or ctx.biz.address or ""
    detail = (
        f"Address: {place}"
        if interview.kind == "in_person" and place
        else (f"Link: {interview.meeting_url}" if interview.meeting_url else "")
    )
    booked = f"Your interview for “{hire.role_title}” is booked for {when}."
    await messaging.to_candidate(
        ctx,
        candidate,
        kind="interview_scheduled",
        text=f"{booked} {detail}".strip()
        + "\nI'll send you a reminder the day before and an hour before.",
        buttons=[
            [
                {"text": "I'll be there", "data": f"confirm:{interview.id}"},
                {"text": "Reschedule", "data": f"resched:{interview.id}"},
                {"text": "Cancel", "data": f"cancel:{interview.id}"},
            ]
        ],
        urgent=True,
    )
    verb = "changed their interview time" if rescheduling else "picked an interview time"
    await messaging.to_owner(
        ctx,
        kind="interview_picked",
        text=f"{candidate.display_name} {verb}: {when}",
        hire_id=hire.id,
        urgent=rescheduling,
    )
    await ctx.log(
        "interview_scheduled", f"Interview with {candidate.display_name}: {when}", hire_id=hire.id
    )
    return interview


async def confirm(ctx: Ctx, interview: Interview) -> Interview:
    if interview.status == "confirmed":
        return interview
    move(interview, InterviewStatus.CONFIRMED)
    candidate = await candidates.load(ctx, interview.candidate_id)
    await ctx.log(
        "interview_confirmed",
        f"{candidate.display_name} confirmed they'll be there",
        hire_id=interview.hire_id,
    )
    return interview


async def reschedule_by_candidate(ctx: Ctx, interview: Interview) -> Interview:
    if interview.status not in {"scheduled", "confirmed"}:
        raise Problem(409, "invalid-state-transition", current_status=interview.status)
    if interview.reschedule_count >= scheduling.CANDIDATE_RESCHEDULE_LIMIT:
        raise Problem(409, "reschedule-limit")
    row, avail = await availability(ctx)
    proposals = scheduling.propose(
        avail,
        candidates=1,
        now=ctx.now,
        busy=await busy(ctx, exclude=interview.id),
        holidays=default_holidays(ctx.now.date()),
        duration=row.session_minutes if row else scheduling.DEFAULT_DURATION,
        gap=row.gap_minutes if row else scheduling.DEFAULT_GAP,
    )
    slots = proposals[0] if proposals else []
    if not slots:
        raise Problem(409, "slot-unavailable", "There are no other free times left")
    interview.reschedule_count += 1
    interview.proposed_slots = [s.to_dict() for s in slots]
    interview.version += 1
    candidate = await candidates.load(ctx, interview.candidate_id)
    hire = await hires.load(ctx, interview.hire_id)
    buttons = [
        [{"text": s.label(), "data": f"pick:{interview.id}:{i}"}] for i, s in enumerate(slots)
    ]
    await messaging.to_candidate(
        ctx,
        candidate,
        kind="reschedule",
        text="These times are free; pick one (your current time stays until you choose a new one):",
        buttons=buttons,
        urgent=True,
    )
    await messaging.to_owner(
        ctx,
        kind="reschedule_requested",
        text=f"{candidate.display_name} asked to change their interview time for “{hire.role_title}”.",
        hire_id=hire.id,
        urgent=True,
    )
    return interview


async def cancel_by_candidate(ctx: Ctx, interview: Interview) -> Interview:
    move(interview, InterviewStatus.CANCELLED)
    candidate = await candidates.load(ctx, interview.candidate_id)
    if candidate.status == CandidateStatus.INTERVIEW_SCHEDULED:
        await candidates.set_status(
            ctx, candidate, CandidateStatus.SHORTLISTED, actor_type="candidate"
        )
    hire = await hires.load(ctx, interview.hire_id)
    await messaging.to_owner(
        ctx,
        kind="interview_cancelled",
        text=f"{candidate.display_name} cancelled their interview for “{hire.role_title}”.",
        hire_id=hire.id,
        urgent=True,
    )
    await ctx.log(
        "interview_cancelled", f"{candidate.display_name} cancelled the interview", hire_id=hire.id
    )
    return interview


async def create(ctx: Ctx, body: schemas.InterviewCreate) -> Interview:
    ctx.require_power(Power.MESSAGE)
    candidate = await candidates.load(ctx, body.candidate_id)
    hire = await hires.load(ctx, candidate.hire_id)
    hires.ensure_active(hire)
    if candidate.status not in {CandidateStatus.SHORTLISTED, CandidateStatus.SCREENED}:
        raise Problem(409, "invalid-state-transition", current_status=candidate.status)
    if candidate.status == CandidateStatus.SCREENED:
        await candidates.set_status(ctx, candidate, CandidateStatus.SHORTLISTED)
    start = body.starts_at
    end = start + timedelta(minutes=scheduling.DEFAULT_DURATION)
    if any(Slot(start, end).overlaps(b) for b in await busy(ctx)):
        raise Problem(409, "slot-unavailable")
    interview = Interview(
        id=new_id("int"),
        tenant_id=ctx.tenant,
        business_id=ctx.tenant,
        hire_id=hire.id,
        candidate_id=candidate.id,
        starts_at=start,
        ends_at=end,
        kind=body.kind,
        place=body.place or ctx.biz.address,
        meeting_url=body.meeting_url,
        status="scheduled",
        reminders=[t.isoformat() for t in scheduling.reminder_times(start, now=ctx.now)],
    )
    ctx.session.add(interview)
    try:
        async with ctx.session.begin_nested():
            await ctx.session.flush()
    except IntegrityError as exc:
        raise Problem(409, "slot-unavailable") from exc
    await candidates.set_status(ctx, candidate, CandidateStatus.INTERVIEW_SCHEDULED)
    if hire.state == HireState.SHORTLIST_READY:
        hires.transition(hire, HireState.INTERVIEWING)
    when = format_datetime(start)
    await messaging.to_candidate(
        ctx,
        candidate,
        kind="interview_scheduled",
        text=f"{ctx.biz.name} has invited you to an interview for “{hire.role_title}” on {when}.",
        buttons=[[{"text": "I'll be there", "data": f"confirm:{interview.id}"}]],
        urgent=True,
        sms_fallback=True,
    )
    await ctx.log(
        "interview_scheduled", f"Interview with {candidate.display_name}: {when}", hire_id=hire.id
    )
    return interview


async def patch(
    ctx: Ctx, interview: Interview, body: schemas.InterviewPatch, if_match: str | None
) -> Interview:
    ctx.require_power(Power.MESSAGE)
    check_if_match(if_match, interview.version)
    candidate = await candidates.load(ctx, interview.candidate_id)
    hire = await hires.load(ctx, interview.hire_id)
    if body.status == "cancelled":
        move(interview, InterviewStatus.CANCELLED)
        if candidate.status == CandidateStatus.INTERVIEW_SCHEDULED:
            await candidates.set_status(ctx, candidate, CandidateStatus.SHORTLISTED)
        await messaging.to_candidate(
            ctx,
            candidate,
            kind="interview_cancelled",
            text=f"Sorry, {ctx.biz.name} has cancelled your interview for “{hire.role_title}”. If a new time comes up, we'll let you know.",
            urgent=True,
        )
        await ctx.log(
            "interview_cancelled",
            f"Interview with {candidate.display_name} cancelled",
            hire_id=hire.id,
        )
        return interview
    if body.kind:
        interview.kind = body.kind
    if body.place is not None:
        interview.place = body.place
    if body.meeting_url is not None:
        interview.meeting_url = body.meeting_url
    if body.starts_at is not None:
        end = body.starts_at + timedelta(minutes=scheduling.DEFAULT_DURATION)
        if any(
            Slot(body.starts_at, end).overlaps(b) for b in await busy(ctx, exclude=interview.id)
        ):
            raise Problem(409, "slot-unavailable")
        move(interview, InterviewStatus.SCHEDULED)
        interview.starts_at, interview.ends_at = body.starts_at, end
        interview.reminders = [
            t.isoformat() for t in scheduling.reminder_times(body.starts_at, now=ctx.now)
        ]
        try:
            async with ctx.session.begin_nested():
                await ctx.session.flush()
        except IntegrityError as exc:
            raise Problem(409, "slot-unavailable") from exc
        if candidate.status == CandidateStatus.SHORTLISTED:
            await candidates.set_status(ctx, candidate, CandidateStatus.INTERVIEW_SCHEDULED)
        await messaging.to_candidate(
            ctx,
            candidate,
            kind="interview_moved",
            text=f"Your interview for “{hire.role_title}” has moved to {format_datetime(body.starts_at)}. Sorry for the change.",
            buttons=[[{"text": "I'll be there", "data": f"confirm:{interview.id}"}]],
            urgent=True,
        )
    interview.version += 1
    return interview


async def outcome(ctx: Ctx, interview: Interview, body: schemas.OutcomeIn) -> Interview:
    ctx.require_power(None)
    candidate = await candidates.load(ctx, interview.candidate_id)
    hire = await hires.load(ctx, interview.hire_id)
    if body.attended:
        move(interview, InterviewStatus.COMPLETED)
        if candidate.status == CandidateStatus.INTERVIEW_SCHEDULED:
            await candidates.set_status(ctx, candidate, CandidateStatus.INTERVIEWED)
    else:
        move(interview, InterviewStatus.NO_SHOW)
        if candidate.status == CandidateStatus.INTERVIEW_SCHEDULED:
            await candidates.set_status(ctx, candidate, CandidateStatus.SHORTLISTED)
    interview.outcome_note = body.note
    remaining = await ctx.session.scalar(
        select(Interview)
        .where(
            Interview.hire_id == hire.id,
            Interview.status.in_(["proposed", "scheduled", "confirmed"]),
        )
        .limit(1)
    )
    if remaining is None and hire.state == HireState.INTERVIEWING:
        hires.transition(hire, HireState.DECIDING)
    await ctx.log(
        "interview_outcome",
        f"{candidate.display_name}: {'came to the interview' if body.attended else 'did not show up'}",
        hire_id=hire.id,
    )
    return interview


def ics(ctx: Ctx, interview: Interview, hire: HireProject, candidate: Candidate) -> str:
    if interview.starts_at is None or interview.ends_at is None:
        raise Problem(409, "invalid-state-transition", "the interview has no time yet")
    return scheduling.build_ics(
        uid=interview.id,
        slot=Slot(interview.starts_at, interview.ends_at),
        summary=f"Interview: {hire.role_title} — {candidate.display_name}",
        description=f"{ctx.biz.name} · Niroo",
        location=interview.place or interview.meeting_url or "",
        stamp=ctx.now,
    )


async def listing(
    ctx: Ctx,
    *,
    hire_id: str | None,
    status: str | None,
    start: datetime | None,
    end: datetime | None,
) -> list[schemas.InterviewOut]:
    stmt = (
        select(Interview, Candidate.display_name)
        .join(Candidate, Candidate.id == Interview.candidate_id)
        .where(Interview.business_id == ctx.tenant)
    )
    if hire_id:
        stmt = stmt.where(Interview.hire_id == hire_id)
    if status:
        stmt = stmt.where(Interview.status.in_(status.split(",")))
    if start:
        stmt = stmt.where(Interview.starts_at >= start)
    if end:
        stmt = stmt.where(Interview.starts_at < end)
    rows = (
        await ctx.session.execute(
            stmt.order_by(Interview.starts_at.asc().nulls_last(), Interview.created_at)
        )
    ).all()
    return [views.interview_out(i, name) for i, name in rows]
