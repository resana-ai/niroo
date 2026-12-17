from datetime import date, datetime
from typing import Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from niroo_common.problems import NUL_DETAIL, has_nul

HireStateName = Literal[
    "intake",
    "salary",
    "ad_draft",
    "awaiting_publish_approval",
    "published",
    "collecting",
    "screening",
    "shortlist_ready",
    "interviewing",
    "deciding",
    "paused",
    "completed",
    "cancelled",
]
CandidateStatusName = Literal[
    "new",
    "screening",
    "screened",
    "shortlisted",
    "interview_scheduled",
    "interviewed",
    "hired",
    "rejected",
    "withdrawn",
]
Power = Literal["project", "publish", "message", "decide"]


class Model(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    @model_validator(mode="before")
    @classmethod
    def _no_nul(cls, data: Any) -> Any:
        if has_nul(data):
            raise ValueError(NUL_DETAIL)
        return data


class Money(Model):
    amount: int
    currency: Literal["IRR"] = "IRR"


class UserOut(Model):
    id: str
    name: str | None = None
    phone_verified: bool = False


class Membership(Model):
    business_id: str
    name: str
    role: Literal["owner", "delegate", "viewer"]
    powers: list[str]
    plan: str
    pending_budgets: int = 0


class MeOut(Model):
    user: UserOut
    businesses: list[Membership]


class BusinessCreate(Model):
    name: str = Field(min_length=2, max_length=120)
    city: str = Field(min_length=2, max_length=60)
    industry: Literal[
        "cafe_restaurant", "retail", "office", "workshop", "clinic", "startup", "other"
    ] = "other"
    size: Literal["1-5", "6-10", "11-20", "21-50"] = "6-10"
    area: str | None = Field(default=None, max_length=120)
    address: str | None = Field(default=None, max_length=300)
    tone: Literal["friendly", "formal"] = "friendly"


class BusinessPatch(Model):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    city: str | None = Field(default=None, min_length=2, max_length=60)
    industry: (
        Literal["cafe_restaurant", "retail", "office", "workshop", "clinic", "startup", "other"]
        | None
    ) = None
    size: Literal["1-5", "6-10", "11-20", "21-50"] | None = None
    area: str | None = Field(default=None, max_length=120)
    address: str | None = Field(default=None, max_length=300)
    tone: Literal["friendly", "formal"] | None = None
    retention_months: int | None = Field(default=None, ge=1, le=6)
    pool_enabled: bool | None = None


class BusinessOut(Model):
    id: str
    name: str
    owner_name: str
    city: str
    area: str | None
    address: str | None
    industry: str
    size: str
    verified_phone: bool
    timezone: str
    plan: str
    tone: str
    status: str
    retention_months: int
    pool_enabled: bool
    version: int
    created_at: datetime
    resana_org_id: str | None = Field(
        default=None, description="On the Resana stack: the Resana company this business is"
    )


class ResanaOrgLink(Model):
    org_id: str = Field(min_length=3, max_length=64)


class MemberOut(Model):
    id: str
    business_id: str
    display_name: str
    role: str
    powers: list[str]
    status: str
    resana_user_id: str | None
    created_at: datetime


class MemberInvite(Model):
    display_name: str = Field(min_length=2, max_length=120)
    role: Literal["delegate", "viewer"] = "delegate"
    powers: list[Power] = Field(default_factory=list)

    @model_validator(mode="after")
    def _viewers_have_no_powers(self) -> Self:
        if self.role == "viewer" and self.powers:
            raise ValueError("read-only members can't have approval powers")
        return self


class MemberInviteOut(Model):
    member: MemberOut
    invite_url: str
    expires_at: datetime


class MemberPatch(Model):
    powers: list[Power]


class InviteAccept(Model):
    token: str = Field(min_length=10, max_length=200)


class InvitationOut(Model):
    business_id: str
    business_name: str
    city: str
    owner_name: str
    display_name: str
    role: str
    powers: list[str]
    expires_at: datetime | None
    already_member: bool


class LinkTokenOut(Model):
    token: str
    bale_url: str
    telegram_url: str
    expires_at: datetime


class QuestionOut(Model):
    id: str
    text: str
    type: str = "text"


class RefusalOut(Model):
    attribute: str
    span: str
    alternative: str


class SalarySuggestionOut(Model):
    sufficient: bool
    min: int | None
    max: int | None
    currency: Literal["IRR"] = "IRR"
    period: Literal["monthly"] = "monthly"
    source: str
    scope: str | None
    place: str
    window_days: int
    sample_size: int
    text: str


Shift = Literal["morning", "afternoon", "evening", "night", "rotating", "full_day"]
StaffingMode = Literal["coverage", "pending", "history"]


class StaffingProposal(Model):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    branch: str = Field(min_length=1, max_length=100, pattern=r"^[^\x00-\x1f\x7f]+$")
    shift: Shift
    effective_from: date
    salary_rial: int = Field(strict=True, ge=1, le=9_999_999_999_999)
    benefits_rial: int = Field(strict=True, ge=0, le=9_999_999_999_999)
    assumptions: str = Field(min_length=1, max_length=600)


class StaffingDecision(Model):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    decision: Literal["approve", "reject"]
    note: str | None = Field(default=None, max_length=400)


class StaffingBudget(StaffingProposal):
    id: str
    hire_id: str
    role_title: str
    seats: int
    requester_name: str
    approver_name: str
    created_at: datetime
    decided_at: datetime | None
    decision_note: str | None
    status: Literal["pending", "approved", "rejected"]
    currency: Literal["IRR"] = "IRR"


class StaffedHire(Model):
    candidate_id: str
    name: str
    starts: date


class StaffingRow(Model):
    budget: StaffingBudget
    hires: list[StaffedHire]
    can_approve: bool


class StaffingReport(Model):
    mode: StaffingMode
    today: date
    as_of: date
    branches: list[str]
    approver_name: str
    is_approver: bool
    pending_count: int
    page: int
    pages: int
    total: int
    approved_seats: int
    active_hires: int
    shortfall: int
    items: list[StaffingRow]


class HireCreate(Model):
    text: str = Field(min_length=2, max_length=2000)
    headcount: int | None = Field(default=None, ge=1, le=50)
    channel_origin: Literal["web", "bale", "telegram", "mcp"] = "web"


class IntakeAnswer(Model):
    answer: str = Field(min_length=1, max_length=2000)


class SummaryRow(Model):
    label: str
    value: str


class IntakeLine(Model):
    author: Literal["owner", "niroo"]
    text: str
    tone: Literal["", "warning"] = ""


class IntakeOut(Model):
    hire_id: str
    state: HireStateName
    understood: dict[str, Any]
    next_question: QuestionOut | None
    questions_left: int
    refused: list[RefusalOut] = Field(default_factory=list)
    reply: str = ""
    salary_suggestion: SalarySuggestionOut | None = None
    summary: list[SummaryRow] = Field(default_factory=list)
    pending_action_id: str | None = None
    transcript: list[IntakeLine] = Field(default_factory=list)


class SalaryOut(Model):
    min: int | None
    max: int | None
    currency: Literal["IRR"] = "IRR"
    period: Literal["monthly"] = "monthly"
    negotiable: bool = False
    insurance: bool | None = None
    source: str | None = None
    sample_size: int | None = None
    in_words: dict[str, str] = Field(default_factory=dict)
    warning: Literal["too_low", "too_high"] | None = None


class ScheduleOut(Model):
    days: list[int]
    start: str | None
    end: str | None
    shift: str | None
    employment_type: str | None
    label: str


class NextStep(Model):
    kind: str
    text: str


class Counts(Model):
    candidates: int = 0
    completed: int = 0
    shortlisted: int = 0
    interviews: int = 0
    pending_approvals: int = 0


class ProjectManager(Model):
    id: str
    name: str


class HireOut(Model):
    manager: ProjectManager | None = None
    id: str
    role_title: str
    state: HireStateName
    paused_from: str | None
    outcome: str | None
    headcount: int
    hired_count: int
    industry: str
    city: str | None
    area: str | None
    schedule: ScheduleOut
    salary: SalaryOut
    experience_min_years: float | None
    start: str | None
    must_have: list[str]
    nice_to_have: list[str]
    show_salary: bool
    shortlist_size: int
    shortlist_quorum: int
    collecting: bool
    always_on: bool
    channel_origin: str
    started_at: datetime | None
    published_at: datetime | None
    expires_at: datetime | None
    created_at: datetime
    version: int
    counts: Counts
    next_step: NextStep
    intake: IntakeOut | None = None


HireSort = Literal["newest", "oldest", "role", "closing"]
HireCapacity = Literal["vacant", "multiple", "no_applicants"]


class HireFilter(Model):
    """What a list of projects can be asked for; everything is looked up in the database."""

    state: Literal["active", "open", "paused", "completed", "cancelled", "closed", "all"] | None = (
        None
    )
    q: str | None = Field(
        default=None,
        max_length=80,
        description="Words of the role, location or assigned project manager",
    )
    stage: HireStateName | None = None
    city: str | None = Field(default=None, max_length=80)
    capacity: HireCapacity | None = Field(
        default=None, description="Open positions, two or more open positions, or no applicants yet"
    )
    pending: bool = Field(default=False, description="Only projects that wait for an approval")
    sort: HireSort = "newest"


class HireListQuery(HireFilter):
    page: int = Field(default=1, ge=1, le=100_000)
    limit: int = Field(default=20, ge=1, le=100)
    cursor: str | None = Field(default=None, description="next_cursor of the answer before")


class HirePage(Model):
    items: list[HireOut]
    next_cursor: str | None = None
    total: int
    page: int
    pages: int
    cities: list[str] = Field(description="First 200 distinct cities of projects in this view")
    cities_truncated: bool = Field(
        default=False, description="Other cities can be selected with the exact city filter."
    )


class HirePatch(Model):
    manager_member_id: str | None = Field(
        default=None,
        min_length=1,
        max_length=40,
        description="Owner only. Send this field alone with If-Match. Null clears the assignment.",
    )
    role_title: str | None = Field(default=None, min_length=2, max_length=120)
    headcount: int | None = Field(default=None, ge=1, le=50)
    area: str | None = Field(default=None, max_length=120)
    city: str | None = Field(default=None, max_length=60)
    hours: str | None = Field(default=None, max_length=200)
    salary_min: int | None = Field(default=None, ge=0)
    salary_max: int | None = Field(default=None, ge=0)
    salary_negotiable: bool | None = None
    insurance: bool | None = None
    experience_min_years: float | None = Field(default=None, ge=0, le=40)
    start: str | None = Field(default=None, max_length=80)
    must_have: list[str] | None = None
    nice_to_have: list[str] | None = None
    show_salary: bool | None = None
    shortlist_size: int | None = Field(default=None, ge=4, le=8)
    shortlist_quorum: int | None = Field(default=None, ge=1, le=100)
    always_on: bool | None = None


class FunnelOut(Model):
    views: int
    starts: int
    completions: int
    shortlisted: int
    interviews: int
    hired: int


class ChannelStat(Model):
    channel: str
    mode: str
    status: str
    clicks: int
    starts: int
    completions: int


class HireSummaryOut(Model):
    hire_id: str
    funnel: FunnelOut
    channels: list[ChannelStat]
    time_to_publish_minutes: float | None
    time_to_shortlist_hours: float | None
    time_to_hire_days: float | None


class InsightHires(Model):
    active: int
    drafts: int
    filled: int
    unfilled: int
    cancelled: int


class InsightFunnel(Model):
    applied: int
    screened: int
    shortlisted: int
    interviewed: int
    hired: int


class InsightBands(Model):
    strong: int
    possible: int
    weak: int


class InsightSource(Model):
    source: str
    applied: int
    screened: int
    strong: int
    hired: int


class InsightBucket(Model):
    start: date
    applied: int
    screened: int


class InsightInterviews(Model):
    held: int
    no_show: int
    show_rate: float | None


class InsightsOut(Model):
    days: int
    since: date
    bucket_days: int
    hires: InsightHires
    funnel: InsightFunnel
    bands: InsightBands
    sources: list[InsightSource]
    series: list[InsightBucket]
    interviews: InsightInterviews
    median_hours_to_shortlist: float | None
    median_days_to_hire: float | None


class Variant(Model):
    title: str
    body: str


class BiasFlagOut(Model):
    attribute: str
    span: str
    alternative: str


class AdChecks(Model):
    bias_flags: list[BiasFlagOut]
    abuse_risk: str
    abuse_reasons: list[str]


class ScreeningQuestionIO(Model):
    key: str = Field(min_length=1, max_length=40)
    order: int = Field(default=0, ge=0, le=10)
    text: str = Field(min_length=2, max_length=300)
    type: Literal["yes_no", "choice", "number", "text"]
    criterion: str = Field(min_length=1, max_length=60)
    options: list[str] = Field(default_factory=list)
    voice_allowed: bool = True
    weight: int = Field(default=1, ge=1, le=3)
    expect: dict[str, Any] = Field(default_factory=dict)


class AdOut(Model):
    id: str
    hire_id: str
    version: int
    status: str
    fact_sheet: dict[str, Any]
    variants: dict[str, Variant]
    options: dict[str, Any]
    screening_questions: list[ScreeningQuestionIO]
    approved_by: str | None
    approved_at: datetime | None
    created_at: datetime
    change_note: str | None
    checks: AdChecks
    pending_action_id: str | None = None
    public_url: str | None = None


class AdPut(Model):
    fact_sheet: dict[str, Any] | None = None
    variants: dict[str, Variant] | None = None
    change_note: str | None = Field(default=None, max_length=200)


class AdRegenerate(Model):
    instruction: str = Field(min_length=2, max_length=300)


class AdVersionOut(Model):
    id: str
    version: int
    status: str
    change_note: str | None
    approved_at: datetime | None
    created_at: datetime


class QuestionsPut(Model):
    items: list[ScreeningQuestionIO]


class QuestionsOut(Model):
    items: list[ScreeningQuestionIO]
    ad_version: int
    needs_approval: bool


class CandidateQuestionOut(Model):
    id: str
    candidate_id: str
    display_name: str
    text: str
    status: str
    answer: str | None
    asked_count: int
    created_at: datetime


class CandidateQuestionAnswer(Model):
    answer: str = Field(min_length=1, max_length=1000)
    add_to_fact_sheet: bool = False


class TrackingOut(Model):
    kind: str
    code: str
    url: str
    clicks: int
    starts: int
    completions: int


class PublicationOut(Model):
    id: str
    channel: str
    mode: str
    status: str
    url: str | None
    tracking_code: str | None
    guide: dict[str, Any] | None
    posted_at: datetime | None
    error: str | None
    links: list[TrackingOut]
    board_links: dict[str, str] = Field(
        default_factory=dict,
        description="A board ad done by the paired browser: manage_url and applicants_url",
    )
    synced_at: datetime | None = Field(
        default=None, description="When the board ad's applicants were last read"
    )


Board = Literal["divar", "jobinja", "e-estekhdam", "karboom", "jobvision", "irantalent"]


class PublicationCreate(Model):
    channel: Literal["resana", "own_bale", "own_telegram", "boards"] | Board
    mode: Literal["companion", "guided_manual"] | None = Field(
        default=None,
        description="A board is posted by your paired browser; guided_manual only when you ask",
    )


class CompanionTaskOut(Model):
    id: str
    publication_id: str | None
    kind: str
    provider: str
    status: str
    progress: str | None = None
    attention: dict[str, Any] | None = None
    error: str | None = None
    created_at: datetime | None = None


class HireCompanionOut(Model):
    available: bool
    status: dict[str, Any] | None = None
    tasks: list[CompanionTaskOut]


class SyncOut(Model):
    publication_id: str
    queued: bool
    task_id: str


class MarkPosted(Model):
    url: str | None = Field(default=None, max_length=400)


class BotsOut(Model):
    bale: str
    telegram: str


class ChannelCreate(Model):
    platform: Literal["bale", "telegram"]
    handle: str = Field(min_length=2, max_length=120)
    title: str = Field(default="", max_length=120)


class ChannelOut(Model):
    id: str
    platform: str
    handle: str
    title: str
    bot_is_admin: bool
    verified_at: datetime | None
    status: str


class CandidateListItem(Model):
    id: str
    display_name: str
    status: CandidateStatusName
    band: str | None
    score: float | None
    source: str
    channel: str
    completed: bool
    completed_at: datetime | None
    created_at: datetime
    added_by: str
    has_cv: bool
    assessment_pending: bool


class CandidateCreate(Model):
    name: str = Field(min_length=2, max_length=120)
    phone: str = Field(min_length=10, max_length=20)
    send_link: bool = True


class CandidateCreateOut(Model):
    candidate: CandidateListItem
    pending_action_id: str | None


class AnswerOut(Model):
    question_id: str
    question: str
    text: str
    display: str | None
    from_voice: bool
    at: datetime | None


class CriterionOut(Model):
    criterion: str
    question_key: str
    verdict: str
    weight: int
    reason: str | None
    concern: str | None
    evidence: str


class AssessmentOut(Model):
    criteria: list[CriterionOut]
    match_score: float
    band: str
    concerns: list[str]
    reasons: list[dict[str, Any]]
    model_version: str
    prompt_version: str
    created_at: datetime


class NoteOut(Model):
    id: str
    author_name: str
    body: str
    created_at: datetime


class NoteIn(Model):
    body: str = Field(min_length=1, max_length=2000)


class MessageIn(Model):
    text: str = Field(min_length=1, max_length=1000)


class TimelineItem(Model):
    kind: str
    summary: str
    actor: str
    at: datetime


class InterviewOut(Model):
    id: str
    hire_id: str
    candidate_id: str
    display_name: str
    status: str
    starts_at: datetime | None
    ends_at: datetime | None
    label: str | None
    kind: str
    place: str | None
    meeting_url: str | None
    proposed_slots: list[dict[str, str]]
    reschedule_count: int
    version: int


class CandidateDetail(Model):
    id: str
    hire_id: str
    full_name: str
    display_name: str
    phone: str | None
    status: CandidateStatusName
    band: str | None
    score: float | None
    source: str
    channel: str
    added_by: str
    consent_at: datetime | None
    completed_at: datetime | None
    created_at: datetime
    session_state: str | None
    answers: list[AnswerOut]
    assessment: AssessmentOut | None
    assessment_pending: bool
    cv: dict[str, Any] | None
    notes: list[NoteOut]
    timeline: list[TimelineItem]
    interviews: list[InterviewOut]
    questions: list[CandidateQuestionOut]
    handoffs: list[dict[str, Any]]
    decision: dict[str, Any] | None


class TranscriptItem(Model):
    direction: Literal["in", "out"]
    text: str
    from_voice: bool
    at: datetime


class FileLinkOut(Model):
    url: str
    expires_in: int


class ShortlistReason(Model):
    text: str
    ref: dict[str, Any]


class ShortlistItemOut(Model):
    shortlist_item_id: str
    candidate_id: str
    display_name: str
    rank: int
    band: str
    reasons: list[ShortlistReason]
    concerns: list[str]
    owner_choice: Literal["interview", "later", "no"] | None


class ShortlistOut(Model):
    shortlist_id: str | None
    generated_at: datetime | None
    screened_count: int
    items: list[ShortlistItemOut]
    rest_summary: str
    insufficient: bool = False
    suggestions: list[str] = Field(default_factory=list)
    ready_at: datetime | None = None


class ChoiceIn(Model):
    choice: Literal["interview", "later", "no"]
    note: str | None = Field(default=None, max_length=1000)


class NextAction(Model):
    kind: str
    status: str


class ChoiceOut(Model):
    shortlist_item_id: str
    choice: str
    next_actions: list[NextAction]


class DecisionIn(Model):
    type: Literal["advance", "reject", "hire"]
    start_date: date | None = None
    note: str | None = Field(default=None, max_length=1000)


class DecisionNext(Model):
    kind: str
    pending_count: int
    preview_url: str


class DecisionOut(Model):
    decision_id: str
    candidate_status: CandidateStatusName
    hire_state: HireStateName
    next: DecisionNext | None = None


class RejectionPreviewItem(Model):
    candidate_id: str
    display_name: str
    status: str
    message: str


class RejectionPreviewOut(Model):
    items: list[RejectionPreviewItem]
    count: int


class RejectionConfirmIn(Model):
    candidate_ids: list[str] = Field(min_length=0, max_length=300)


class RejectionConfirmOut(Model):
    rejected: int
    hire_state: HireStateName
    outcome: str | None


class InterviewCreate(Model):
    candidate_id: str
    starts_at: datetime
    kind: Literal["in_person", "phone", "video"] = "in_person"
    place: str | None = Field(default=None, max_length=300)
    meeting_url: str | None = Field(default=None, max_length=300)


class InterviewPatch(Model):
    starts_at: datetime | None = None
    status: Literal["cancelled"] | None = None
    kind: Literal["in_person", "phone", "video"] | None = None
    place: str | None = Field(default=None, max_length=300)
    meeting_url: str | None = Field(default=None, max_length=300)


class ProposeIn(Model):
    candidate_ids: list[str] | None = None
    kind: Literal["in_person", "phone", "video"] = "in_person"
    place: str | None = Field(default=None, max_length=300)
    meeting_url: str | None = Field(default=None, max_length=300)


class ProposalOut(Model):
    candidate_id: str
    display_name: str
    slots: list[dict[str, str]]


class ProposeOut(Model):
    pending_action_id: str
    approval_id: str | None
    proposals: list[ProposalOut]
    invite_text: str


class OutcomeIn(Model):
    attended: bool
    note: str | None = Field(default=None, max_length=1000)


class ApprovalOut(Model):
    id: str
    action: str
    hire_id: str | None
    role_title: str | None
    summary: str
    payload: dict[str, Any]
    required_power: str | None
    status: str
    approval_request_id: str | None
    created_at: datetime
    can_decide: bool
    version: int


class ApprovalDecisionIn(Model):
    decision: Literal["approve", "reject"]
    payload: dict[str, Any] | None = None


class ApprovalDecisionOut(Model):
    id: str
    status: str
    executed: bool


class RequestConfirmed(Model):
    id: str
    status: str
    link: str | None = Field(default=None, description="A one-time link this person passes on")


class ActivityOut(Model):
    id: str
    hire_id: str | None
    kind: str
    summary: str
    actor: str
    actor_name: str | None
    approval_ref: str | None
    at: datetime
    undoable: bool


class MemoryItemOut(Model):
    id: str
    key: str
    value: str
    updated_at: datetime | None = None


AutoAction = Literal["message_ack", "message_reviewing", "invite"]


def _default_auto_actions() -> list[AutoAction]:
    return ["message_ack", "message_reviewing"]


class AutonomyIO(Model):
    profile: Literal["observe", "suggest", "act_with_approval", "autonomous_within_limits"] = (
        "act_with_approval"
    )
    auto_actions: list[AutoAction] = Field(default_factory=_default_auto_actions)
    daily_caps: dict[str, int] = Field(default_factory=lambda: {"auto_messages": 50, "invites": 20})
    quiet_hours: dict[str, str] = Field(default_factory=lambda: {"start": "21:00", "end": "08:00"})


class WeeklySlotIO(Model):
    weekday: int = Field(ge=0, le=6)
    start: str = Field(pattern=r"^\d{2}:\d{2}$")
    end: str = Field(pattern=r"^\d{2}:\d{2}$")


class AvailabilityIn(Model):
    expected_version: int | None = Field(
        default=None, ge=1, description="Use the preview version. Stale confirmations return 412."
    )
    text: str | None = Field(default=None, max_length=300)
    weekly_slots: list[WeeklySlotIO] | None = None
    exceptions: list[date] | None = None
    session_minutes: int | None = Field(default=None, ge=10, le=90)
    gap_minutes: int | None = Field(default=None, ge=0, le=60)
    confirm: bool = True


class AvailabilityOut(Model):
    weekly_slots: list[WeeklySlotIO]
    exceptions: list[date]
    summary: str
    timezone: str
    session_minutes: int
    gap_minutes: int
    confirmed: bool
    version: int


class TemplateIO(Model):
    kind: Literal["ack", "reviewing", "invite", "reminder", "reject", "hired"]
    body: str = Field(min_length=5, max_length=1000)
    approved_for_auto: bool = False


class TemplatesIO(Model):
    tone: Literal["friendly", "formal"] = "friendly"
    items: list[TemplateIO]


class NotificationsIO(Model):
    preferred_channel: Literal["web", "bale", "telegram"] = "web"
    quiet_start: str = Field(default="22:00", pattern=r"^\d{2}:\d{2}$")
    quiet_end: str = Field(default="08:00", pattern=r"^\d{2}:\d{2}$")
    digest_enabled: bool = True
    digest_at: str = Field(default="09:00", pattern=r"^\d{2}:\d{2}$")


class NotificationsPatch(Model):
    preferred_channel: Literal["web", "bale", "telegram"] | None = None
    quiet_start: str | None = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    quiet_end: str | None = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    digest_enabled: bool | None = None
    digest_at: str | None = Field(default=None, pattern=r"^\d{2}:\d{2}$")


class CalendarIO(Model):
    connection_id: str | None = Field(default=None, max_length=64)


class CreditOut(Model):
    id: str
    kind: str
    status: str
    hire_id: str | None
    expires_at: datetime | None
    created_at: datetime


class PlanOut(Model):
    plan: str
    credits: list[CreditOut]
    active_projects: int
    concurrent_limit: int
    usage: dict[str, int]
    prices: dict[str, Money]


class CheckoutIn(Model):
    product: Literal["project", "extension", "plus"]
    hire_id: str | None = None


class CheckoutOut(Model):
    session_id: str
    checkout_url: str


class ExportIn(Model):
    kind: Literal["candidates_csv", "project_pdf", "business_archive"]
    hire_id: str | None = None


class ExportOut(Model):
    id: str
    kind: str
    status: str
    url: str | None
    expires_at: datetime | None
    created_at: datetime


class CaptchaOut(Model):
    challenge: str
    difficulty: int


class CaptchaIn(Model):
    challenge: str = Field(max_length=200)
    nonce: str = Field(max_length=40)


class PublicFacts(Model):
    role_title: str
    business_name: str
    duties: list[str]
    days_hours: str
    employment_type: str | None
    salary: str | None
    insurance: bool | None
    location: str
    requirements: list[str]
    nice_to_have: list[str]
    benefits: list[str]
    start: str | None


class PublicJobOut(Model):
    code: str
    title: str
    open: bool
    facts: PublicFacts
    body: str
    bale_url: str
    telegram_url: str
    anti_fraud: str
    published_at: datetime | None


class ApplyIn(Model):
    name: str = Field(min_length=2, max_length=120)
    phone: str | None = Field(default=None, max_length=20)
    captcha: CaptchaIn


class ApplyOut(Model):
    candidate_token: str
    conversation: str
    status_url: str
    resumed: bool


class PublicCandidateOut(Model):
    display_name: str
    status: CandidateStatusName
    status_text: str
    role_title: str
    business_name: str
    session_state: str | None
    progress: dict[str, int]
    interview: dict[str, Any] | None
    can_withdraw: bool
    unsubscribed: bool
    pool_offer: bool = False
    pool_until: datetime | None = None


class PublicMessageIn(Model):
    text: str = Field(default="", max_length=2000)
    action: str | None = Field(default=None, max_length=120)

    @model_validator(mode="after")
    def _text_or_action(self) -> Self:
        if not self.text.strip() and not self.action:
            raise ValueError("text or action is required")
        return self


class OwnerChatIn(PublicMessageIn):
    hire_id: str | None = Field(default=None, max_length=40)


class ChatTicketOut(Model):
    ticket: str
    conversation: str
    ws_url: str
    poll_url: str
    expires_in: int


class ChatReplyOut(Model):
    messages: list[dict[str, Any]]
    context: dict[str, Any] = Field(default_factory=dict)


class PickIn(Model):
    slot_index: int = Field(ge=0, le=10)


class DataRequestIn(Model):
    kind: Literal["erase", "export"]


class DataRequestOut(Model):
    otp_id: str
    masked_phone: str


class DataVerifyIn(Model):
    otp_id: str
    code: str = Field(min_length=4, max_length=8)
    kind: Literal["erase", "export"]


class ReportIn(Model):
    code: str = Field(max_length=20)
    reason: Literal["asks_money", "asks_otp", "asks_id", "fake_business", "discriminatory", "other"]
    details: str | None = Field(default=None, max_length=1000)
    captcha: CaptchaIn


WebhookEventType = Literal[
    "niroo.hire.started",
    "niroo.job.published",
    "niroo.shortlist.ready",
    "niroo.candidate.status_changed",
    "niroo.hire.completed",
]


class WebhookCreate(Model):
    url: str = Field(min_length=10, max_length=500)
    events: list[WebhookEventType] | None = None
    description: str | None = Field(default=None, max_length=200)


class WebhookOut(Model):
    id: str
    url: str
    description: str | None
    events: list[str]
    status: str
    failures: int
    last_delivery_at: datetime | None
    created_at: datetime


class WebhookCreated(Model):
    webhook: WebhookOut
    secret: str


class WebhookTestOut(Model):
    event_id: str
    delivered: bool
    status: int | None
    error: str | None


class WebhookDeliveryOut(Model):
    id: str
    event_id: str
    event_type: str
    status: str
    attempts: int
    last_status: int | None
    last_error: str | None
    next_attempt_at: datetime
    delivered_at: datetime | None
    created_at: datetime


class FairnessFlipOut(Model):
    hire_id: str
    attribute: str
    statement: str
    question_key: str
    placement: Literal["before", "after"]
    band_before: str
    band_after: str
    score_before: float
    score_after: float


class FairnessCheckOut(Model):
    id: str
    run_at: datetime
    sampled: int
    perturbations: int
    flips: int
    by_attribute: dict[str, int]
    details: list[FairnessFlipOut]


class FairnessSurveyOut(Model):
    responses: int
    minimum: int
    average: float | None
    distribution: dict[str, int] | None


class SurveyAnswerIn(Model):
    score: int = Field(ge=1, le=5)


class PoolAnswerIn(Model):
    join: bool


class PoolAnswerOut(Model):
    member: bool
    business_name: str
    expires_at: datetime | None


class PoolEntryOut(Model):
    id: str
    candidate_id: str
    display_name: str
    role_title: str
    city: str | None
    band: str | None
    source_hire_id: str
    joined_at: datetime
    expires_at: datetime
    last_invited_at: datetime | None


class AbuseReportOut(Model):
    id: str
    hire_id: str | None
    source: str
    reason: str
    details: str | None
    status: str
    created_at: datetime


class SuspendIn(Model):
    reason: str = Field(min_length=3, max_length=300)


class StatusOut(Model):
    status: str
    detail: str | None = None


AssistTask = Literal["summarize", "classify", "suggest", "explain", "draft"]
AssistTone = Literal["neutral", "good", "warn", "risk"]
AssistSource = Literal["model", "rules"]
ASSIST_SURFACE = r"^[a-z0-9_.-]+$"


class AssistLabelIn(Model):
    value: str = Field(min_length=1, max_length=40)
    description: str = Field(default="", max_length=200)


class AssistIn(Model):
    product: str | None = Field(
        default=None, max_length=20, description="Ignored: the answer is always for Niroo"
    )
    surface: str = Field(min_length=1, max_length=64, pattern=ASSIST_SURFACE)
    task: AssistTask
    locale: Literal["en", "fa"] = "en"
    title: str | None = Field(default=None, max_length=200)
    context: dict[str, Any]
    labels: list[AssistLabelIn] | None = Field(default=None, min_length=2, max_length=12)
    instruction: str | None = Field(default=None, max_length=500)
    refresh: bool = False


class AssistPointOut(Model):
    text: str
    tone: AssistTone


class AssistLabelOut(Model):
    value: str
    confidence: float
    rationale: str


class AssistActionOut(Model):
    label: str
    prompt: str


class AssistOut(Model):
    task: AssistTask
    headline: str
    points: list[AssistPointOut]
    label: AssistLabelOut | None
    actions: list[AssistActionOut]
    draft: str | None
    source: AssistSource
    model: str | None
    cached: bool
    generated_at: datetime


class SortItemIn(Model):
    id: str = Field(min_length=1, max_length=64)
    text: str = Field(min_length=1, max_length=2000)


class SortIn(Model):
    product: str | None = Field(
        default=None, max_length=20, description="Ignored: the answer is always for Niroo"
    )
    surface: str = Field(min_length=1, max_length=64, pattern=ASSIST_SURFACE)
    locale: Literal["en", "fa"] = "en"
    labels: list[AssistLabelIn] = Field(min_length=2, max_length=12)
    items: list[SortItemIn] = Field(min_length=1, max_length=25)
    instruction: str | None = Field(default=None, max_length=500)
    refresh: bool = False


class SortedItemOut(Model):
    id: str
    label: str | None
    confidence: float
    rationale: str


class SortOut(Model):
    items: list[SortedItemOut]
    source: AssistSource
    model: str | None
    cached: bool
