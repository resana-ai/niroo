from enum import StrEnum


class HireState(StrEnum):
    INTAKE = "intake"
    SALARY = "salary"
    AD_DRAFT = "ad_draft"
    AWAITING_PUBLISH_APPROVAL = "awaiting_publish_approval"
    PUBLISHED = "published"
    COLLECTING = "collecting"
    SCREENING = "screening"
    SHORTLIST_READY = "shortlist_ready"
    INTERVIEWING = "interviewing"
    DECIDING = "deciding"
    PAUSED = "paused"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class Outcome(StrEnum):
    HIRED = "hired"
    CLOSED_UNFILLED = "closed_unfilled"
    CANCELLED = "cancelled"


RUNNING = frozenset(
    {
        HireState.PUBLISHED,
        HireState.COLLECTING,
        HireState.SCREENING,
        HireState.SHORTLIST_READY,
        HireState.INTERVIEWING,
        HireState.DECIDING,
    }
)
DRAFTING = frozenset(
    {HireState.INTAKE, HireState.SALARY, HireState.AD_DRAFT, HireState.AWAITING_PUBLISH_APPROVAL}
)
TERMINAL = frozenset({HireState.COMPLETED, HireState.CANCELLED})
OPEN = frozenset(set(HireState) - TERMINAL)
COLLECTING_CANDIDATES = frozenset(
    {
        HireState.COLLECTING,
        HireState.SCREENING,
        HireState.SHORTLIST_READY,
        HireState.INTERVIEWING,
        HireState.DECIDING,
    }
)

_HIRE: dict[HireState, frozenset[HireState]] = {
    HireState.INTAKE: frozenset({HireState.SALARY, HireState.CANCELLED}),
    HireState.SALARY: frozenset({HireState.AD_DRAFT, HireState.CANCELLED}),
    HireState.AD_DRAFT: frozenset({HireState.AWAITING_PUBLISH_APPROVAL, HireState.CANCELLED}),
    HireState.AWAITING_PUBLISH_APPROVAL: frozenset(
        {HireState.AD_DRAFT, HireState.PUBLISHED, HireState.CANCELLED}
    ),
    HireState.PUBLISHED: frozenset({HireState.COLLECTING}),
    HireState.COLLECTING: frozenset({HireState.SCREENING, HireState.SHORTLIST_READY}),
    HireState.SCREENING: frozenset({HireState.SHORTLIST_READY}),
    HireState.SHORTLIST_READY: frozenset({HireState.INTERVIEWING, HireState.DECIDING}),
    HireState.INTERVIEWING: frozenset({HireState.DECIDING}),
    HireState.DECIDING: frozenset({HireState.INTERVIEWING, HireState.COMPLETED}),
    HireState.PAUSED: frozenset({HireState.CANCELLED, HireState.COMPLETED}),
    HireState.COMPLETED: frozenset(),
    HireState.CANCELLED: frozenset(),
}
for _state in RUNNING:
    _HIRE[_state] = _HIRE[_state] | {HireState.PAUSED, HireState.CANCELLED, HireState.COMPLETED}


class InvalidTransition(Exception):
    def __init__(self, entity: str, current: str, target: str) -> None:
        super().__init__(f"{entity}: {current} -> {target}")
        self.entity, self.current, self.target = entity, current, target


def can_hire(current: HireState, target: HireState) -> bool:
    return target in _HIRE[current]


def hire_transition(
    current: HireState, target: HireState, *, paused_from: HireState | None = None
) -> HireState:
    if current is HireState.PAUSED and target not in {HireState.CANCELLED, HireState.COMPLETED}:
        if paused_from is None or target is not paused_from:
            raise InvalidTransition("hire", current, target)
        return target
    if not can_hire(current, target):
        raise InvalidTransition("hire", current, target)
    return target


class CandidateStatus(StrEnum):
    NEW = "new"
    SCREENING = "screening"
    SCREENED = "screened"
    SHORTLISTED = "shortlisted"
    INTERVIEW_SCHEDULED = "interview_scheduled"
    INTERVIEWED = "interviewed"
    HIRED = "hired"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"


CANDIDATE_CLOSED = frozenset(
    {CandidateStatus.HIRED, CandidateStatus.REJECTED, CandidateStatus.WITHDRAWN}
)
HUMAN_ONLY_STATUSES = frozenset({CandidateStatus.HIRED, CandidateStatus.REJECTED})
_CANDIDATE: dict[CandidateStatus, frozenset[CandidateStatus]] = {
    CandidateStatus.NEW: frozenset({CandidateStatus.SCREENING, CandidateStatus.WITHDRAWN}),
    CandidateStatus.SCREENING: frozenset({CandidateStatus.SCREENED, CandidateStatus.WITHDRAWN}),
    CandidateStatus.SCREENED: frozenset(
        {CandidateStatus.SHORTLISTED, CandidateStatus.REJECTED, CandidateStatus.WITHDRAWN}
    ),
    CandidateStatus.SHORTLISTED: frozenset(
        {CandidateStatus.INTERVIEW_SCHEDULED, CandidateStatus.REJECTED, CandidateStatus.WITHDRAWN}
    ),
    CandidateStatus.INTERVIEW_SCHEDULED: frozenset(
        {
            CandidateStatus.INTERVIEWED,
            CandidateStatus.SHORTLISTED,
            CandidateStatus.REJECTED,
            CandidateStatus.WITHDRAWN,
        }
    ),
    CandidateStatus.INTERVIEWED: frozenset({CandidateStatus.HIRED, CandidateStatus.REJECTED}),
    CandidateStatus.HIRED: frozenset(),
    CandidateStatus.REJECTED: frozenset(),
    CandidateStatus.WITHDRAWN: frozenset(),
}


def candidate_transition(current: CandidateStatus, target: CandidateStatus) -> CandidateStatus:
    if target not in _CANDIDATE[current]:
        raise InvalidTransition("candidate", current, target)
    return target


def can_candidate(current: CandidateStatus, target: CandidateStatus) -> bool:
    return target in _CANDIDATE[current]


class InterviewStatus(StrEnum):
    PROPOSED = "proposed"
    SCHEDULED = "scheduled"
    CONFIRMED = "confirmed"
    COMPLETED = "completed"
    NO_SHOW = "no_show"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


INTERVIEW_BOOKED = frozenset({InterviewStatus.SCHEDULED, InterviewStatus.CONFIRMED})
INTERVIEW_OPEN = frozenset(
    {InterviewStatus.PROPOSED, InterviewStatus.SCHEDULED, InterviewStatus.CONFIRMED}
)
_INTERVIEW: dict[InterviewStatus, frozenset[InterviewStatus]] = {
    InterviewStatus.PROPOSED: frozenset(
        {InterviewStatus.SCHEDULED, InterviewStatus.EXPIRED, InterviewStatus.CANCELLED}
    ),
    InterviewStatus.SCHEDULED: frozenset(
        {
            InterviewStatus.CONFIRMED,
            InterviewStatus.SCHEDULED,
            InterviewStatus.CANCELLED,
            InterviewStatus.COMPLETED,
            InterviewStatus.NO_SHOW,
        }
    ),
    InterviewStatus.CONFIRMED: frozenset(
        {
            InterviewStatus.SCHEDULED,
            InterviewStatus.CANCELLED,
            InterviewStatus.COMPLETED,
            InterviewStatus.NO_SHOW,
        }
    ),
    InterviewStatus.COMPLETED: frozenset(),
    InterviewStatus.NO_SHOW: frozenset(),
    InterviewStatus.CANCELLED: frozenset(),
    InterviewStatus.EXPIRED: frozenset(),
}


def interview_transition(current: InterviewStatus, target: InterviewStatus) -> InterviewStatus:
    if target not in _INTERVIEW[current]:
        raise InvalidTransition("interview", current, target)
    return target


class SessionState(StrEnum):
    STARTED = "started"
    COMPLETED = "completed"
    ABANDONED = "abandoned"
    HANDED_OFF = "handed_off"


CORE_STATUS: dict[CandidateStatus, str] = {
    CandidateStatus.NEW: "submitted",
    CandidateStatus.SCREENING: "in_review",
    CandidateStatus.SCREENED: "in_review",
    CandidateStatus.SHORTLISTED: "in_review",
    CandidateStatus.INTERVIEW_SCHEDULED: "interview",
    CandidateStatus.INTERVIEWED: "interview",
    CandidateStatus.HIRED: "hired",
    CandidateStatus.REJECTED: "rejected",
    CandidateStatus.WITHDRAWN: "withdrawn",
}


CANDIDATE_STATUS_TEXT: dict[str, str] = {
    "new": "Your application has been received",
    "screening": "Your screening chat is in progress",
    "screened": "Your answers are in and being reviewed",
    "shortlisted": "Your application is being reviewed",
    "interview_scheduled": "Your interview has been scheduled",
    "interviewed": "Your interview is done; the result is on its way",
    "hired": "Congratulations! You've been selected",
    "rejected": "You weren't selected this time",
    "withdrawn": "You withdrew your application",
}
HIRE_STATE_LABELS: dict[str, str] = {
    "intake": "Intake",
    "salary": "Salary",
    "ad_draft": "Ad draft",
    "awaiting_publish_approval": "Waiting for approval",
    "published": "Published",
    "collecting": "Collecting candidates",
    "screening": "Screening",
    "shortlist_ready": "Shortlist ready",
    "interviewing": "Interviewing",
    "deciding": "Deciding",
    "paused": "Paused",
    "completed": "Closed",
    "cancelled": "Cancelled",
}
