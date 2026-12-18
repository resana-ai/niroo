from datetime import datetime, timedelta

from sqlalchemy import func, select

from niroo_api.db import set_tenant
from niroo_api.models import (
    Business,
    BusinessMember,
    Candidate,
    CandidateQuestion,
    Handoff,
    HireProject,
    Interview,
    PendingAction,
    Publication,
    ScreeningSession,
)
from niroo_api.services import (
    approvals,
    companion,
    fairness,
    hires,
    messaging,
    shortlists,
    views,
    webhooks,
)
from niroo_api.services.context import SYSTEM, Ctx
from niroo_domain import assessment
from niroo_domain.jalali import TEHRAN, format_datetime
from niroo_domain.states import RUNNING, HireState


async def _tenants(ctx: Ctx) -> list[Business]:
    rows = (await ctx.session.scalars(select(Business).where(Business.status == "active"))).all()
    return list(rows)


async def run_all(ctx: Ctx) -> dict[str, int]:
    results: dict[str, int] = {"fairness": await fairness.weekly(ctx)}
    for business in await _tenants(ctx):
        await set_tenant(ctx.session, business.id)
        ctx.business = business
        ctx.member = None
        for name, sweep in SWEEPS.items():
            results[name] = results.get(name, 0) + await sweep(ctx)
        await ctx.session.flush()
    return results


async def approval_reminders(ctx: Ctx) -> int:
    count = 0
    rows = (
        await ctx.session.scalars(
            select(PendingAction).where(
                PendingAction.tenant_id == ctx.tenant, PendingAction.status == "pending"
            )
        )
    ).all()
    for pa in rows:
        age = ctx.now - pa.created_at
        if pa.action == approvals.AGENT_REQUEST:
            if age > timedelta(days=approvals.REQUEST_DAYS):
                pa.status = "expired"
                approvals.forget_values(pa)
                count += 1
            continue
        if age >= timedelta(hours=72) and pa.reminders_sent < 3:
            pa.reminders_sent = 3
            pa.last_reminded_at = ctx.now
            if pa.hire_id:
                hire = await ctx.session.get(HireProject, pa.hire_id)
                if hire is not None and hire.state in {s.value for s in RUNNING}:
                    hire.paused_from = hire.state
                    hires.transition(hire, HireState.PAUSED)
                    await ctx.log(
                        "auto_paused",
                        "No reply for 72 hours: the project was paused and nothing was approved on your behalf",
                        hire_id=hire.id,
                        actor=SYSTEM,
                    )
                    await _still_reviewing_all(ctx, hire)
                    await messaging.to_owner(
                        ctx,
                        kind="project_paused",
                        text=f"“{hire.role_title}” was paused because there was no reply for 72 hours. Tap “Resume” whenever you're ready.",
                        hire_id=hire.id,
                        buttons=[[{"text": "Resume", "data": f"resume:{hire.id}"}]],
                        urgent=True,
                    )
            count += 1
        elif (age >= timedelta(hours=24) and pa.reminders_sent < 2) or (
            age >= timedelta(hours=4) and pa.reminders_sent < 1
        ):
            pa.reminders_sent += 1
            pa.last_reminded_at = ctx.now
            await messaging.to_owner(
                ctx,
                kind="approval_reminder",
                text=f"Reminder: “{pa.summary}” is waiting for your approval.",
                hire_id=pa.hire_id,
                buttons=[
                    [
                        {"text": "Approve", "data": f"apr:{pa.id}:approve"},
                        {"text": "Reject", "data": f"apr:{pa.id}:reject"},
                    ]
                ],
            )
            count += 1
    return count


async def _still_reviewing_all(ctx: Ctx, hire: HireProject) -> None:
    waiting = (
        await ctx.session.scalars(
            select(Candidate).where(
                Candidate.hire_id == hire.id,
                Candidate.status.in_(["screened", "shortlisted"]),
                Candidate.reviewing_sent_at.is_(None),
            )
        )
    ).all()
    for candidate in waiting:
        candidate.reviewing_sent_at = ctx.now
        await messaging.to_candidate(
            ctx,
            candidate,
            kind="reviewing",
            text=await messaging.render(ctx, "reviewing", candidate, hire),
        )


async def abandoned_sessions(ctx: Ctx) -> int:
    count = 0
    rows = (
        await ctx.session.execute(
            select(ScreeningSession, Candidate)
            .join(Candidate, Candidate.id == ScreeningSession.candidate_id)
            .where(ScreeningSession.tenant_id == ctx.tenant, ScreeningSession.state == "started")
        )
    ).all()
    for session, candidate in rows:
        last = candidate.last_message_at or session.created_at
        if ctx.now - last >= timedelta(days=7):
            session.state = "abandoned"
            count += 1
        elif (
            ctx.now - last >= timedelta(hours=24)
            and session.reminded_at is None
            and candidate.consent_at is not None
        ):
            session.reminded_at = ctx.now
            hire = await ctx.session.get(HireProject, candidate.hire_id)
            role = hire.role_title if hire else ""
            await messaging.to_candidate(
                ctx,
                candidate,
                kind="session_reminder",
                text=f"Your application chat for “{role}” isn't finished yet; pick up right here whenever you like.",
            )
            count += 1
    return count


async def still_reviewing(ctx: Ctx) -> int:
    count = 0
    cutoff = ctx.now - timedelta(hours=72)
    rows = (
        await ctx.session.scalars(
            select(Candidate).where(
                Candidate.tenant_id == ctx.tenant,
                Candidate.status.in_(["screened", "shortlisted"]),
                Candidate.completed_at <= cutoff,
                Candidate.reviewing_sent_at.is_(None),
            )
        )
    ).all()
    for candidate in rows:
        hire = await ctx.session.get(HireProject, candidate.hire_id)
        if hire is None or hire.state not in {s.value for s in RUNNING}:
            continue
        candidate.reviewing_sent_at = ctx.now
        await messaging.to_candidate(
            ctx,
            candidate,
            kind="reviewing",
            text=await messaging.render(ctx, "reviewing", candidate, hire),
        )
        count += 1
    return count


async def interview_reminders(ctx: Ctx) -> int:
    count = 0
    rows = (
        await ctx.session.scalars(
            select(Interview).where(
                Interview.tenant_id == ctx.tenant, Interview.status.in_(["scheduled", "confirmed"])
            )
        )
    ).all()
    for interview in rows:
        due = [r for r in interview.reminders if datetime.fromisoformat(r) <= ctx.now]
        if not due or interview.starts_at is None:
            continue
        interview.reminders = [r for r in interview.reminders if r not in due]
        candidate = await ctx.session.get(Candidate, interview.candidate_id)
        hire = await ctx.session.get(HireProject, interview.hire_id)
        if candidate is None or hire is None:
            continue
        when = format_datetime(interview.starts_at)
        place = (
            f"Address: {interview.place}"
            if interview.kind == "in_person" and interview.place
            else (f"Link: {interview.meeting_url}" if interview.meeting_url else "")
        )
        await messaging.to_candidate(
            ctx,
            candidate,
            kind="reminder",
            text=await messaging.render(ctx, "reminder", candidate, hire, when=when, place=place),
            buttons=[
                [
                    {"text": "I'll be there", "data": f"confirm:{interview.id}"},
                    {"text": "Reschedule", "data": f"resched:{interview.id}"},
                ]
            ],
            urgent=True,
            sms_fallback=True,
        )
        await messaging.to_owner(
            ctx,
            kind="interview_reminder",
            text=f"Reminder: interview with {candidate.display_name} for “{hire.role_title}”, {when}.",
            hire_id=hire.id,
        )
        count += 1
    return count


async def pick_expiry(ctx: Ctx) -> int:
    count = 0
    rows = (
        await ctx.session.scalars(
            select(Interview).where(
                Interview.tenant_id == ctx.tenant, Interview.status == "proposed"
            )
        )
    ).all()
    for interview in rows:
        age = ctx.now - (interview.proposed_at or interview.created_at)
        candidate = await ctx.session.get(Candidate, interview.candidate_id)
        if candidate is None:
            continue
        if age >= timedelta(hours=48):
            interview.status = "expired"
            await messaging.to_owner(
                ctx,
                kind="invite_expired",
                text=f"{candidate.display_name} didn't pick an interview time within 48 hours.",
                hire_id=interview.hire_id,
            )
            count += 1
        elif age >= timedelta(hours=24) and interview.pick_reminded_at is None:
            interview.pick_reminded_at = ctx.now
            buttons = [
                [
                    {
                        "text": format_datetime(datetime.fromisoformat(s["starts_at"])),
                        "data": f"pick:{interview.id}:{i}",
                    }
                ]
                for i, s in enumerate(interview.proposed_slots)
            ]
            await messaging.to_candidate(
                ctx,
                candidate,
                kind="pick_reminder",
                text="Reminder: you haven't picked an interview time yet.",
                buttons=buttons,
            )
            count += 1
    return count


async def post_interview(ctx: Ctx) -> int:
    count = 0
    rows = (
        await ctx.session.scalars(
            select(Interview).where(
                Interview.tenant_id == ctx.tenant,
                Interview.status.in_(["scheduled", "confirmed"]),
                Interview.ends_at <= ctx.now - timedelta(minutes=30),
                Interview.outcome_asked_at.is_(None),
            )
        )
    ).all()
    for interview in rows:
        interview.outcome_asked_at = ctx.now
        candidate = await ctx.session.get(Candidate, interview.candidate_id)
        await messaging.to_owner(
            ctx,
            kind="interview_outcome",
            text=f"How did the interview with {candidate.display_name if candidate else 'the candidate'} go? Did they come?",
            hire_id=interview.hire_id,
            buttons=[
                [
                    {"text": "They came", "data": f"attended:{interview.id}"},
                    {"text": "No-show", "data": f"noshow:{interview.id}"},
                ]
            ],
        )
        count += 1
    return count


async def followups(ctx: Ctx) -> int:
    count = 0
    cutoff = ctx.now - timedelta(hours=24)
    for handoff in (
        await ctx.session.scalars(
            select(Handoff).where(
                Handoff.tenant_id == ctx.tenant,
                Handoff.status == "open",
                Handoff.created_at <= cutoff,
                Handoff.reminded_at.is_(None),
            )
        )
    ).all():
        handoff.reminded_at = ctx.now
        await messaging.to_owner(
            ctx,
            kind="handoff_reminder",
            text=f"A candidate has been waiting 24 hours for your reply: “{handoff.message[:120]}”",
            hire_id=handoff.hire_id,
            buttons=[[{"text": "Reply", "data": f"ho:{handoff.id}"}]],
        )
        count += 1
    for question in (
        await ctx.session.scalars(
            select(CandidateQuestion).where(
                CandidateQuestion.tenant_id == ctx.tenant,
                CandidateQuestion.status == "pending_owner",
                CandidateQuestion.created_at <= cutoff,
                CandidateQuestion.reminded_at.is_(None),
            )
        )
    ).all():
        question.reminded_at = ctx.now
        await messaging.to_owner(
            ctx,
            kind="question_reminder",
            text=f"A candidate's question is still unanswered: “{question.text[:120]}”",
            hire_id=question.hire_id,
            buttons=[[{"text": "Answer", "data": f"cq:{question.id}"}]],
        )
        count += 1
    for pub in (
        await ctx.session.scalars(
            select(Publication).where(
                Publication.tenant_id == ctx.tenant,
                Publication.status == "awaiting_manual",
                Publication.created_at <= cutoff,
                Publication.reminded_at.is_(None),
            )
        )
    ).all():
        pub.reminded_at = ctx.now
        await messaging.to_owner(
            ctx,
            kind="manual_publish_reminder",
            text=f"Did you post the ad on {approvals.channel_label(pub.channel)}? The ready-made text is on the ad page.",
            hire_id=pub.hire_id,
            buttons=[[{"text": "Posted it", "data": f"pub:{pub.id}:posted"}]],
        )
        count += 1
    return count


async def quorum(ctx: Ctx) -> int:
    count = 0
    # Shortlisting always needs at least one screened candidate. Count the
    # eligible candidates in one tenant-scoped query, including on large accounts.
    completed_by_hire = (
        select(Candidate.hire_id, func.count().label("completed"))
        .where(
            Candidate.tenant_id == ctx.tenant,
            Candidate.band.is_not(None),
            Candidate.status == "screened",
        )
        .group_by(Candidate.hire_id)
        .subquery()
    )
    rows = await ctx.session.execute(
        select(HireProject, completed_by_hire.c.completed)
        .join(completed_by_hire, completed_by_hire.c.hire_id == HireProject.id)
        .where(
            HireProject.business_id == ctx.tenant,
            HireProject.state.in_(["collecting", "screening"]),
        )
    )
    for hire, completed in rows:
        if assessment.shortlist_due(
            completed=completed,
            published_at=hire.published_at,
            now=ctx.now,
            quorum=hire.shortlist_quorum,
        ):
            await shortlists.build(ctx, hire)
            count += 1
    return count


async def incremental_cards(ctx: Ctx) -> int:
    if ctx.now.astimezone(TEHRAN).hour < 10:
        return 0
    count = 0
    for hire in (
        await ctx.session.scalars(
            select(HireProject).where(
                HireProject.business_id == ctx.tenant,
                HireProject.state.in_(["shortlist_ready", "interviewing", "deciding"]),
            )
        )
    ).all():
        if await ctx.counter(hire.id, "incremental_card"):
            continue
        await ctx.bump(hire.id, "incremental_card")
        if await shortlists.incremental_card(ctx, hire) is not None:
            count += 1
    return count


async def digest(ctx: Ctx) -> int:
    local = ctx.now.astimezone(TEHRAN)
    owner = await ctx.session.scalar(
        select(BusinessMember).where(
            BusinessMember.business_id == ctx.tenant, BusinessMember.role == "owner"
        )
    )
    if owner is None or not owner.digest_enabled or local.strftime("%H:%M") < owner.digest_at:
        return 0
    if await ctx.counter(ctx.tenant, "digest") > 0:
        return 0
    await ctx.bump(ctx.tenant, "digest")
    since = ctx.now - timedelta(hours=24)
    new = int(
        await ctx.session.scalar(
            select(func.count())
            .select_from(Candidate)
            .where(Candidate.tenant_id == ctx.tenant, Candidate.created_at >= since)
        )
        or 0
    )
    done = int(
        await ctx.session.scalar(
            select(func.count())
            .select_from(Candidate)
            .where(Candidate.tenant_id == ctx.tenant, Candidate.completed_at >= since)
        )
        or 0
    )
    pending = int(
        await ctx.session.scalar(
            select(func.count())
            .select_from(PendingAction)
            .where(PendingAction.tenant_id == ctx.tenant, PendingAction.status == "pending")
        )
        or 0
    )
    active = int(
        await ctx.session.scalar(
            select(func.count())
            .select_from(HireProject)
            .where(
                HireProject.business_id == ctx.tenant,
                HireProject.state.in_([s.value for s in RUNNING]),
            )
        )
        or 0
    )
    if not active and not pending:
        return 0
    await messaging.to_owner(
        ctx,
        kind="daily_digest",
        text=f"Your last 24 hours: {views.plural(new, 'new candidate')}, {views.plural(done, 'finished chat')}, {views.plural(pending, 'item')} waiting for your approval.",
    )
    return 1


async def survey(ctx: Ctx) -> int:
    count = 0
    rows = (
        await ctx.session.scalars(
            select(HireProject).where(
                HireProject.business_id == ctx.tenant,
                HireProject.state == "completed",
                HireProject.completed_at <= ctx.now - timedelta(hours=24),
                HireProject.survey_sent_at.is_(None),
            )
        )
    ).all()
    for hire in rows:
        hire.survey_sent_at = ctx.now
        buttons = [[{"text": str(n), "data": f"survey:{hire.id}:{n}"} for n in range(1, 6)]]
        await messaging.to_owner(
            ctx,
            kind="survey",
            text=f"On a scale of 1 to 5, how much did Niroo help you hire for “{hire.role_title}”?",
            hire_id=hire.id,
            buttons=buttons,
        )
        for candidate in (
            await ctx.session.scalars(
                select(Candidate).where(
                    Candidate.hire_id == hire.id,
                    Candidate.completed_at.is_not(None),
                    Candidate.unsubscribed.is_(False),
                )
            )
        ).all():
            await messaging.to_candidate(
                ctx,
                candidate,
                kind="fairness_survey",
                text=(
                    "One optional, anonymous question: how fair and clear did this application feel, "
                    "from 1 (not at all) to 5 (very)? Your answer is never shown to the employer."
                ),
                buttons=[[{"text": str(n), "data": f"fair:{hire.id}:{n}"} for n in range(1, 6)]],
            )
        count += 1
    return count


SWEEPS = {
    "approval_reminders": approval_reminders,
    "abandoned_sessions": abandoned_sessions,
    "still_reviewing": still_reviewing,
    "interview_reminders": interview_reminders,
    "pick_expiry": pick_expiry,
    "post_interview": post_interview,
    "followups": followups,
    "quorum": quorum,
    "incremental_cards": incremental_cards,
    "webhooks": webhooks.dispatch,
    "digest": digest,
    "survey": survey,
    "companion": companion.sweep,
}
