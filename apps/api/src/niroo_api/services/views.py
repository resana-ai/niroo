from collections.abc import Sequence
from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from niroo_api import money, schemas
from niroo_api.models import ActivityItem, Candidate, HireProject, Interview, PendingAction
from niroo_api.settings import get_settings
from niroo_domain.intake import QUESTIONS as INTAKE_QUESTIONS
from niroo_domain.intake import HireNeeds, IntakeState, Understanding, summary
from niroo_domain.jalali import format_datetime
from niroo_domain.states import HireState

NEXT_STEP_TEXT: dict[str, tuple[str, str]] = {
    "intake": ("answer_intake", "A few quick questions about who you need"),
    "salary": ("set_salary", "Confirm the pay"),
    "ad_draft": ("review_ad", "Review the draft ad"),
    "awaiting_publish_approval": ("approve_publish", "The ad is waiting for your approval"),
    "published": ("wait", "The ad is live; waiting for candidates"),
    "collecting": ("share", "Share the ad link; candidates are chatting with Niroo"),
    "screening": ("wait", "Candidates are being screened"),
    "shortlist_ready": ("review_shortlist", "Your shortlist is ready; pick who to interview"),
    "interviewing": ("interviews", "Interviews are under way"),
    "deciding": ("decide", "Record the outcome and approve the messages"),
    "paused": ("resume", "The project is paused"),
    "completed": ("done", "The project is closed"),
    "cancelled": ("done", "The project was cancelled"),
}
DEFAULT_NAME = "Candidate"


def plural(count: int, singular: str, many: str | None = None) -> str:
    return f"{count} {singular if count == 1 else many or singular + 's'}"


def schedule_out(needs: HireNeeds) -> schemas.ScheduleOut:
    s = needs.schedule
    return schemas.ScheduleOut(
        days=s.days,
        start=s.start,
        end=s.end,
        shift=s.shift,
        employment_type=s.employment_type,
        label=s.label(),
    )


def salary_out(needs: HireNeeds, suggestion: dict[str, Any] | None) -> schemas.SalaryOut:
    s = needs.salary
    limits = {"monthly": get_settings().pay_limits_toman}
    low, high = (v // money.RIALS if v else None for v in (s.min_rial, s.max_rial))
    return schemas.SalaryOut(
        min=s.min_rial,
        max=s.max_rial,
        negotiable=s.negotiable,
        insurance=s.insurance,
        source=(suggestion or {}).get("source") if s.source == "suggestion" else "owner",
        sample_size=(suggestion or {}).get("sample_size"),
        in_words=money.in_words(low, high or low, "monthly"),
        warning=money.warning(low, "monthly", limits) or money.warning(high, "monthly", limits),
    )


async def hire_counts(session: AsyncSession, hire_id: str) -> schemas.Counts:
    return (await counts_of(session, [hire_id]))[hire_id]


async def counts_of(session: AsyncSession, hire_ids: Sequence[str]) -> dict[str, schemas.Counts]:
    """The counts of several hires with the same three queries as for one."""
    if not hire_ids:
        return {}
    by_status: dict[str, dict[str, int]] = {hire_id: {} for hire_id in hire_ids}
    completed: dict[str, int] = {}
    people = await session.execute(
        select(
            Candidate.hire_id,
            Candidate.status,
            func.count(),
            func.count(Candidate.completed_at),
        )
        .where(Candidate.hire_id.in_(hire_ids))
        .group_by(Candidate.hire_id, Candidate.status)
    )
    for hire_id, status, count, done in people:
        by_status[hire_id][status] = count
        completed[hire_id] = completed.get(hire_id, 0) + done
    interviews = await session.execute(
        select(Interview.hire_id, func.count())
        .where(
            Interview.hire_id.in_(hire_ids),
            Interview.status.in_(["scheduled", "confirmed", "completed"]),
        )
        .group_by(Interview.hire_id)
    )
    pending = await session.execute(
        select(PendingAction.hire_id, func.count())
        .where(PendingAction.hire_id.in_(hire_ids), PendingAction.status == "pending")
        .group_by(PendingAction.hire_id)
    )
    talks = {hire_id: count for hire_id, count in interviews}
    waiting = {hire_id: count for hire_id, count in pending}
    return {
        hire_id: schemas.Counts(
            candidates=sum(found.values()),
            completed=completed.get(hire_id, 0),
            shortlisted=sum(
                found.get(status, 0)
                for status in ("shortlisted", "interview_scheduled", "interviewed", "hired")
            ),
            interviews=talks.get(hire_id, 0),
            pending_approvals=waiting.get(hire_id, 0),
        )
        for hire_id, found in by_status.items()
    }


def intake_out(
    hire: HireProject,
    state: IntakeState,
    *,
    understood: dict[str, Any] | None = None,
    reply: str = "",
    summary: list[tuple[str, str]] | None = None,
    pending_action_id: str | None = None,
    salary_text: str | None = None,
) -> schemas.IntakeOut:
    question = None
    if state.current:
        q = INTAKE_QUESTIONS[state.current]
        question = schemas.QuestionOut(id=q.id, text=question_text(state, salary_text), type=q.type)
    suggestion = hire.salary_suggestion
    return schemas.IntakeOut(
        hire_id=hire.id,
        state=HireState(hire.state).value,
        understood=understood
        if understood is not None
        else Understanding(state.needs, []).understood(),
        next_question=question,
        questions_left=state.questions_left,
        refused=[schemas.RefusalOut(**r) for r in state.refused],
        reply=reply,
        salary_suggestion=schemas.SalarySuggestionOut(**suggestion) if suggestion else None,
        summary=[schemas.SummaryRow(label=a, value=b) for a, b in (summary or [])],
        pending_action_id=pending_action_id,
        transcript=[schemas.IntakeLine.model_validate(line) for line in state.log],
    )


INTAKE_VISIBLE = frozenset({"intake", "salary", "ad_draft", "awaiting_publish_approval"})


def current_intake(hire: HireProject) -> IntakeState:
    # Older partial edits updated the project facts but left the conversation snapshot behind.
    data = {**hire.intake, "needs": hire.needs} if hire.needs else hire.intake
    return IntakeState.from_dict(data)


def question_text(state: IntakeState, salary_text: str | None = None) -> str:
    if not state.current:
        return ""
    text = INTAKE_QUESTIONS[state.current].text
    return f"{salary_text}\n{text}" if state.current == "salary" and salary_text else text


def hire_out(
    hire: HireProject,
    counts: schemas.Counts,
    *,
    manager: schemas.ProjectManager | None = None,
    with_intake: bool = False,
    publish_action: str | None = None,
) -> schemas.HireOut:
    needs = HireNeeds.from_dict(hire.needs)
    kind, text = NEXT_STEP_TEXT[hire.state]
    intake = None
    if with_intake and hire.intake and hire.state in INTAKE_VISIBLE:
        state = current_intake(hire)
        intake = (
            intake_out(hire, state)
            if hire.state in {"intake", "salary"}
            else intake_out(
                hire, state, summary=summary(state.needs), pending_action_id=publish_action
            )
        )
    return schemas.HireOut(
        id=hire.id,
        manager=manager,
        role_title=hire.role_title or needs.role_title or "",
        state=HireState(hire.state).value,
        paused_from=hire.paused_from,
        outcome=hire.outcome,
        headcount=hire.headcount,
        hired_count=hire.hired_count,
        industry=hire.industry,
        city=needs.city,
        area=needs.area,
        schedule=schedule_out(needs),
        salary=salary_out(needs, hire.salary_suggestion),
        experience_min_years=needs.experience_min_years,
        start=needs.start,
        must_have=needs.must_have,
        nice_to_have=needs.nice_to_have,
        show_salary=hire.show_salary,
        shortlist_size=hire.shortlist_size,
        shortlist_quorum=hire.shortlist_quorum,
        collecting=hire.collecting,
        always_on=hire.always_on,
        channel_origin=hire.channel_origin,
        started_at=hire.started_at,
        published_at=hire.published_at,
        expires_at=hire.expires_at,
        created_at=hire.created_at,
        version=hire.version,
        counts=counts,
        next_step=schemas.NextStep(kind=kind, text=text),
        intake=intake,
    )


def interview_out(interview: Interview, display_name: str) -> schemas.InterviewOut:
    label = format_datetime(interview.starts_at) if interview.starts_at else None
    return schemas.InterviewOut(
        id=interview.id,
        hire_id=interview.hire_id,
        candidate_id=interview.candidate_id,
        display_name=display_name,
        status=interview.status,
        starts_at=interview.starts_at,
        ends_at=interview.ends_at,
        label=label,
        kind=interview.kind,
        place=interview.place,
        meeting_url=interview.meeting_url,
        proposed_slots=[
            {**s, "label": format_datetime(datetime.fromisoformat(s["starts_at"]))}
            for s in interview.proposed_slots
        ],
        reschedule_count=interview.reschedule_count,
        version=interview.version,
    )


def activity_out(item: ActivityItem, now: datetime) -> schemas.ActivityOut:
    return schemas.ActivityOut(
        id=item.id,
        hire_id=item.hire_id,
        kind=item.kind,
        summary=item.summary,
        actor=item.actor,
        actor_name=item.actor_name,
        approval_ref=item.approval_ref,
        at=item.at,
        undoable=bool(
            item.undo
            and item.undone_at is None
            and item.undoable_until
            and item.undoable_until > now
        ),
    )


def candidate_item(c: Candidate) -> schemas.CandidateListItem:
    return schemas.CandidateListItem(
        id=c.id,
        display_name=c.display_name or DEFAULT_NAME,
        status=c.status,
        band=c.band,
        score=c.score,
        source=c.source,
        channel=c.channel,
        completed=c.completed_at is not None,
        completed_at=c.completed_at,
        created_at=c.created_at,
        added_by=c.added_by,
        has_cv=c.cv_file_key is not None,
        assessment_pending=c.assessment_pending,
    )
