from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    Float,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from niroo_api.db import Base, TenantMixin, TimestampMixin, VersionMixin


class Business(Base, TenantMixin, TimestampMixin, VersionMixin):
    __tablename__ = "businesses"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    owner_user_id: Mapped[str] = mapped_column(String(64), index=True)
    owner_name: Mapped[str] = mapped_column(String(120), default="")
    name: Mapped[str] = mapped_column(String(120))
    city: Mapped[str] = mapped_column(String(60))
    area: Mapped[str | None] = mapped_column(String(120))
    address: Mapped[str | None] = mapped_column(String(300))
    industry: Mapped[str] = mapped_column(String(30), default="other")
    size: Mapped[str] = mapped_column(String(20), default="1-10")
    verified_phone: Mapped[bool] = mapped_column(Boolean, default=False)
    timezone: Mapped[str] = mapped_column(String(40), default="Asia/Tehran")
    plan: Mapped[str] = mapped_column(String(20), default="free")
    plus_until: Mapped[datetime | None]
    tone: Mapped[str] = mapped_column(String(20), default="friendly")
    status: Mapped[str] = mapped_column(String(20), default="active")
    calendar_connection_id: Mapped[str | None] = mapped_column(String(64))
    retention_months: Mapped[int] = mapped_column(Integer, default=6)
    pool_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    # on the Resana stack: the Core company this business is, so Core's MCP gateway and the
    # calls Niroo makes to Core name the same company
    resana_org_id: Mapped[str | None] = mapped_column(String(64), unique=True)

    def current_plan(self, at: datetime) -> str:
        if self.plus_until is not None and self.plus_until > at:
            return "plus"
        return self.plan if self.plan != "plus" else "free"


class BusinessMember(Base, TenantMixin, TimestampMixin):
    __tablename__ = "business_members"
    __table_args__ = (
        Index(
            "uq_business_members_user",
            "business_id",
            "resana_user_id",
            unique=True,
            postgresql_where=text("resana_user_id IS NOT NULL AND status <> 'removed'"),
        ),
    )
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    business_id: Mapped[str] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), index=True
    )
    resana_user_id: Mapped[str | None] = mapped_column(String(64), index=True)
    display_name: Mapped[str] = mapped_column(String(120), default="")
    role: Mapped[str] = mapped_column(String(20))
    powers: Mapped[list[Any]] = mapped_column(default=list)
    status: Mapped[str] = mapped_column(String(20), default="active")
    invite_token_hash: Mapped[str | None] = mapped_column(String(64), index=True)
    invite_expires_at: Mapped[datetime | None]
    agents_delegation_id: Mapped[str | None] = mapped_column(String(64))
    preferred_channel: Mapped[str] = mapped_column(String(20), default="web")
    quiet_start: Mapped[str] = mapped_column(String(5), default="22:00")
    quiet_end: Mapped[str] = mapped_column(String(5), default="08:00")
    digest_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    digest_at: Mapped[str] = mapped_column(String(5), default="09:00")


class ChannelLink(Base, TimestampMixin):
    __tablename__ = "channel_links"
    __table_args__ = (UniqueConstraint("platform", "chat_ref"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    resana_user_id: Mapped[str] = mapped_column(String(64), index=True)
    display_name: Mapped[str] = mapped_column(String(120), default="")
    platform: Mapped[str] = mapped_column(String(20))
    chat_ref: Mapped[str] = mapped_column(String(120))


class LinkToken(Base, TimestampMixin):
    __tablename__ = "link_tokens"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    resana_user_id: Mapped[str] = mapped_column(String(64))
    display_name: Mapped[str] = mapped_column(String(120), default="")
    expires_at: Mapped[datetime]
    used_at: Mapped[datetime | None]


class OwnChannel(Base, TenantMixin, TimestampMixin):
    __tablename__ = "own_channels"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    business_id: Mapped[str] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), index=True
    )
    platform: Mapped[str] = mapped_column(String(20))
    handle: Mapped[str] = mapped_column(String(120))
    title: Mapped[str] = mapped_column(String(120), default="")
    connection_id: Mapped[str | None] = mapped_column(String(64))
    bot_is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    verified_at: Mapped[datetime | None]
    status: Mapped[str] = mapped_column(String(20), default="active")


class AutonomySetting(Base, TenantMixin, VersionMixin):
    __tablename__ = "autonomy_settings"
    business_id: Mapped[str] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), primary_key=True
    )
    profile: Mapped[str] = mapped_column(String(40), default="act_with_approval")
    auto_actions: Mapped[list[Any]] = mapped_column(
        default=lambda: ["message_ack", "message_reviewing"]
    )
    daily_caps: Mapped[dict[str, Any]] = mapped_column(
        default=lambda: {"auto_messages": 50, "invites": 20}
    )
    quiet_hours: Mapped[dict[str, Any]] = mapped_column(
        default=lambda: {"start": "21:00", "end": "08:00"}
    )


class Availability(Base, TenantMixin, VersionMixin):
    __tablename__ = "availability"
    business_id: Mapped[str] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), primary_key=True
    )
    weekly_slots: Mapped[list[Any]] = mapped_column(default=list)
    exceptions: Mapped[list[Any]] = mapped_column(default=list)
    timezone: Mapped[str] = mapped_column(String(40), default="Asia/Tehran")
    session_minutes: Mapped[int] = mapped_column(Integer, default=20)
    gap_minutes: Mapped[int] = mapped_column(Integer, default=10)
    source_text: Mapped[str | None] = mapped_column(Text)


class MessageTemplate(Base, TenantMixin, TimestampMixin):
    __tablename__ = "message_templates"
    __table_args__ = (UniqueConstraint("business_id", "kind", "locale"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    business_id: Mapped[str] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[str] = mapped_column(String(20))
    locale: Mapped[str] = mapped_column(String(5), default="fa")
    body: Mapped[str] = mapped_column(Text)
    approved_for_auto: Mapped[bool] = mapped_column(Boolean, default=False)


class ProjectCredit(Base, TenantMixin, TimestampMixin):
    __tablename__ = "project_credits"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    business_id: Mapped[str] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[str] = mapped_column(String(20))
    checkout_session_id: Mapped[str | None] = mapped_column(String(64), unique=True)
    invoice_ref: Mapped[str | None] = mapped_column(String(64))
    hire_id: Mapped[str | None] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(20), default="available")
    expires_at: Mapped[datetime | None]


class StaffingPlan(Base, TenantMixin, TimestampMixin):
    """Immutable per-project proposal. Only the business owner records its outcome."""

    __tablename__ = "staffing_plans"
    __table_args__ = (
        Index(
            "uq_staffing_plans_pending",
            "hire_id",
            unique=True,
            postgresql_where=text("status = 'pending'"),
        ),
        Index("ix_staffing_plans_coverage", "tenant_id", "status", "hire_id", "effective_from"),
    )
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    hire_id: Mapped[str] = mapped_column(ForeignKey("hire_projects.id", ondelete="CASCADE"))
    role_title: Mapped[str] = mapped_column(String(120))
    branch: Mapped[str] = mapped_column(String(100))
    shift: Mapped[str] = mapped_column(String(20))
    effective_from: Mapped[date] = mapped_column(Date)
    seats: Mapped[int] = mapped_column(Integer)
    salary_rial: Mapped[int] = mapped_column(BigInteger)
    benefits_rial: Mapped[int] = mapped_column(BigInteger)
    assumptions: Mapped[str] = mapped_column(String(600))
    requested_by: Mapped[str] = mapped_column(String(40))
    requester_name: Mapped[str] = mapped_column(String(120))
    approver_id: Mapped[str] = mapped_column(String(40))
    approver_name: Mapped[str] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(16), default="pending")
    decided_at: Mapped[datetime | None]
    decision_note: Mapped[str | None] = mapped_column(String(400))


class HireProject(Base, TenantMixin, TimestampMixin, VersionMixin):
    __tablename__ = "hire_projects"
    __table_args__ = (Index("ix_hire_projects_business_state", "business_id", "state"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    business_id: Mapped[str] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), index=True
    )
    role_title: Mapped[str] = mapped_column(String(120), default="")
    state: Mapped[str] = mapped_column(String(40), default="intake")
    manager_member_id: Mapped[str | None] = mapped_column(
        ForeignKey("business_members.id", ondelete="SET NULL"), index=True
    )
    paused_from: Mapped[str | None] = mapped_column(String(40))
    outcome: Mapped[str | None] = mapped_column(String(30))
    headcount: Mapped[int] = mapped_column(Integer, default=1)
    hired_count: Mapped[int] = mapped_column(Integer, default=0)
    industry: Mapped[str] = mapped_column(String(30), default="other")
    needs: Mapped[dict[str, Any]] = mapped_column(default=dict)
    intake: Mapped[dict[str, Any]] = mapped_column(default=dict)
    salary_suggestion: Mapped[dict[str, Any] | None]
    show_salary: Mapped[bool] = mapped_column(Boolean, default=True)
    shortlist_size: Mapped[int] = mapped_column(Integer, default=6)
    shortlist_quorum: Mapped[int] = mapped_column(Integer, default=10)
    daily_caps: Mapped[dict[str, Any]] = mapped_column(
        default=lambda: {"auto_messages": 50, "invites": 20}
    )
    collecting: Mapped[bool] = mapped_column(Boolean, default=True)
    always_on: Mapped[bool] = mapped_column(Boolean, default=False)
    channel_origin: Mapped[str] = mapped_column(String(20), default="web")
    created_by: Mapped[str] = mapped_column(String(64))
    agent_run_id: Mapped[str | None] = mapped_column(String(64))
    resana_job_id: Mapped[str | None] = mapped_column(String(64))
    credit_id: Mapped[str | None] = mapped_column(String(40))
    started_at: Mapped[datetime | None]
    published_at: Mapped[datetime | None]
    shortlist_at: Mapped[datetime | None]
    completed_at: Mapped[datetime | None]
    expires_at: Mapped[datetime | None] = mapped_column(index=True)
    expiry_warned_at: Mapped[datetime | None]
    refund_checked_at: Mapped[datetime | None]
    survey_sent_at: Mapped[datetime | None]


class JobAd(Base, TenantMixin, TimestampMixin):
    __tablename__ = "job_ads"
    __table_args__ = (UniqueConstraint("hire_id", "version"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    hire_id: Mapped[str] = mapped_column(
        ForeignKey("hire_projects.id", ondelete="CASCADE"), index=True
    )
    version: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="draft")
    fact_sheet: Mapped[dict[str, Any]] = mapped_column(default=dict)
    variants: Mapped[dict[str, Any]] = mapped_column(default=dict)
    options: Mapped[dict[str, Any]] = mapped_column(default=dict)
    screening_questions: Mapped[list[Any]] = mapped_column(default=list)
    change_note: Mapped[str | None] = mapped_column(String(200))
    approved_by: Mapped[str | None] = mapped_column(String(64))
    approved_at: Mapped[datetime | None]


class Publication(Base, TenantMixin, TimestampMixin):
    __tablename__ = "publications"
    __table_args__ = (UniqueConstraint("hire_id", "channel"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    hire_id: Mapped[str] = mapped_column(
        ForeignKey("hire_projects.id", ondelete="CASCADE"), index=True
    )
    channel: Mapped[str] = mapped_column(String(40))
    mode: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default="queued")
    url: Mapped[str | None] = mapped_column(String(400))
    external_ref: Mapped[str | None] = mapped_column(String(64))
    tracking_code: Mapped[str | None] = mapped_column(String(20))
    guide: Mapped[dict[str, Any] | None]
    stats: Mapped[dict[str, Any]] = mapped_column(default=dict)
    # a board ad done by the browser the business paired in Core: the board's manage and
    # applicants pages, the task Niroo waits on, and when the applicants were last read
    board_links: Mapped[dict[str, Any]] = mapped_column(default=dict)
    companion_task: Mapped[str | None] = mapped_column(String(40))
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    synced_at: Mapped[datetime | None]
    error: Mapped[str | None] = mapped_column(String(300))
    posted_at: Mapped[datetime | None]
    removed_at: Mapped[datetime | None]
    reminded_at: Mapped[datetime | None]


class TrackingLink(Base, TenantMixin, TimestampMixin):
    __tablename__ = "tracking_links"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    hire_id: Mapped[str] = mapped_column(
        ForeignKey("hire_projects.id", ondelete="CASCADE"), index=True
    )
    publication_id: Mapped[str | None] = mapped_column(String(40))
    code: Mapped[str] = mapped_column(String(20), unique=True)
    kind: Mapped[str] = mapped_column(String(30))
    channel: Mapped[str] = mapped_column(String(40))
    clicks: Mapped[int] = mapped_column(Integer, default=0)
    starts: Mapped[int] = mapped_column(Integer, default=0)
    completions: Mapped[int] = mapped_column(Integer, default=0)


class Candidate(Base, TenantMixin, TimestampMixin, VersionMixin):
    __tablename__ = "candidates"
    __table_args__ = (
        Index(
            "uq_candidates_phone",
            "tenant_id",
            "hire_id",
            "phone_hash",
            unique=True,
            postgresql_where=text("phone_hash IS NOT NULL"),
        ),
        Index(
            "uq_candidates_identity",
            "tenant_id",
            "hire_id",
            "channel_identity_ref",
            unique=True,
            postgresql_where=text("channel_identity_ref IS NOT NULL"),
        ),
        Index("ix_candidates_hire_status", "hire_id", "status"),
    )
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    hire_id: Mapped[str] = mapped_column(ForeignKey("hire_projects.id", ondelete="CASCADE"))
    ordinal: Mapped[int] = mapped_column(Integer, default=0)
    full_name: Mapped[str] = mapped_column(String(120), default="")
    display_name: Mapped[str] = mapped_column(String(80), default="")
    search_text: Mapped[str] = mapped_column(String(300), default="")
    phone_e164: Mapped[str | None] = mapped_column(String(20))
    phone_hash: Mapped[str | None] = mapped_column(String(64))
    channel: Mapped[str] = mapped_column(String(20), default="web")
    channel_identity_ref: Mapped[str | None] = mapped_column(String(120))
    conversation_ref: Mapped[str | None] = mapped_column(String(160))
    source: Mapped[str] = mapped_column(String(40), default="web")
    tracking_link_id: Mapped[str | None] = mapped_column(String(40))
    cv_file_key: Mapped[str | None] = mapped_column(String(200))
    cv_file_name: Mapped[str | None] = mapped_column(String(200))
    extraction: Mapped[dict[str, Any] | None]
    resana_application_id: Mapped[str | None] = mapped_column(String(64))
    consent_ref: Mapped[str | None] = mapped_column(String(64))
    consent_at: Mapped[datetime | None]
    status: Mapped[str] = mapped_column(String(30), default="new")
    band: Mapped[str | None] = mapped_column(String(20))
    score: Mapped[float | None] = mapped_column(Float)
    assessment_pending: Mapped[bool] = mapped_column(Boolean, default=False)
    assessment_reserved_until: Mapped[datetime | None]
    added_by: Mapped[str] = mapped_column(String(20), default="self")
    token_hash: Mapped[str | None] = mapped_column(String(64), unique=True)
    token_expires_at: Mapped[datetime | None]
    link_version: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    # another applicant of this hire already had this number, and nobody proved whose it is
    claimed_phone_hash: Mapped[str | None] = mapped_column(String(64), index=True)
    unsubscribed: Mapped[bool] = mapped_column(Boolean, default=False)
    last_message_at: Mapped[datetime | None]
    completed_at: Mapped[datetime | None]
    reviewing_sent_at: Mapped[datetime | None]
    retention_until: Mapped[datetime | None]


class ScreeningSession(Base, TenantMixin, TimestampMixin):
    __tablename__ = "screening_sessions"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    candidate_id: Mapped[str] = mapped_column(
        ForeignKey("candidates.id", ondelete="CASCADE"), unique=True
    )
    channel: Mapped[str] = mapped_column(String(20), default="web")
    state: Mapped[str] = mapped_column(String(20), default="started")
    step: Mapped[str] = mapped_column(String(30), default="consent")
    current_index: Mapped[int] = mapped_column(Integer, default=0)
    followed_up: Mapped[list[Any]] = mapped_column(default=list)
    answers: Mapped[list[Any]] = mapped_column(default=list)
    ad_version: Mapped[int] = mapped_column(Integer, default=1)
    handoff_requested: Mapped[bool] = mapped_column(Boolean, default=False)
    consent_at: Mapped[datetime | None]
    completed_at: Mapped[datetime | None]
    reminded_at: Mapped[datetime | None]


class ConversationMessage(Base, TenantMixin):
    __tablename__ = "conversation_messages"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    candidate_id: Mapped[str] = mapped_column(
        ForeignKey("candidates.id", ondelete="CASCADE"), index=True
    )
    direction: Mapped[str] = mapped_column(String(4))
    text: Mapped[str] = mapped_column(Text)
    from_voice: Mapped[bool] = mapped_column(Boolean, default=False)
    audio_file_key: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Assessment(Base, TenantMixin, TimestampMixin):
    __tablename__ = "assessments"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    candidate_id: Mapped[str] = mapped_column(
        ForeignKey("candidates.id", ondelete="CASCADE"), index=True
    )
    hire_id: Mapped[str] = mapped_column(String(40), index=True)
    criteria: Mapped[list[Any]] = mapped_column(default=list)
    reasons: Mapped[list[Any]] = mapped_column(default=list)
    concerns: Mapped[list[Any]] = mapped_column(default=list)
    match_score: Mapped[float] = mapped_column(Float)
    band: Mapped[str] = mapped_column(String(20))
    model_version: Mapped[str] = mapped_column(String(80))
    prompt_version: Mapped[str] = mapped_column(String(120))


class Shortlist(Base, TenantMixin):
    __tablename__ = "shortlists"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    hire_id: Mapped[str] = mapped_column(
        ForeignKey("hire_projects.id", ondelete="CASCADE"), index=True
    )
    generated_at: Mapped[datetime] = mapped_column(server_default=func.now())
    screened_count: Mapped[int] = mapped_column(Integer, default=0)
    rest_summary: Mapped[str] = mapped_column(Text, default="")
    insufficient: Mapped[bool] = mapped_column(Boolean, default=False)
    suggestions: Mapped[list[Any]] = mapped_column(default=list)
    incremental: Mapped[bool] = mapped_column(Boolean, default=False)
    approval_request_id: Mapped[str | None] = mapped_column(String(64))
    playbook_version: Mapped[str] = mapped_column(String(40), default="")


class ShortlistItem(Base, TenantMixin):
    __tablename__ = "shortlist_items"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    shortlist_id: Mapped[str] = mapped_column(
        ForeignKey("shortlists.id", ondelete="CASCADE"), index=True
    )
    hire_id: Mapped[str] = mapped_column(String(40), index=True)
    candidate_id: Mapped[str] = mapped_column(
        ForeignKey("candidates.id", ondelete="CASCADE"), index=True
    )
    rank: Mapped[int] = mapped_column(Integer)
    reasons: Mapped[list[Any]] = mapped_column(default=list)
    concerns: Mapped[list[Any]] = mapped_column(default=list)
    band: Mapped[str] = mapped_column(String(20), default="possible")
    owner_choice: Mapped[str | None] = mapped_column(String(20))
    choice_at: Mapped[datetime | None]
    choice_by: Mapped[str | None] = mapped_column(String(64))
    note: Mapped[str | None] = mapped_column(Text)


class Interview(Base, TenantMixin, TimestampMixin, VersionMixin):
    __tablename__ = "interviews"
    __table_args__ = (Index("ix_interviews_business_start", "business_id", "starts_at"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    business_id: Mapped[str] = mapped_column(String(40), index=True)
    hire_id: Mapped[str] = mapped_column(
        ForeignKey("hire_projects.id", ondelete="CASCADE"), index=True
    )
    candidate_id: Mapped[str] = mapped_column(
        ForeignKey("candidates.id", ondelete="CASCADE"), index=True
    )
    starts_at: Mapped[datetime | None]
    ends_at: Mapped[datetime | None]
    kind: Mapped[str] = mapped_column(String(20), default="in_person")
    place: Mapped[str | None] = mapped_column(String(300))
    meeting_url: Mapped[str | None] = mapped_column(String(300))
    calendar_event_id: Mapped[str | None] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(20), default="proposed")
    proposed_slots: Mapped[list[Any]] = mapped_column(default=list)
    reminders: Mapped[list[Any]] = mapped_column(default=list)
    reschedule_count: Mapped[int] = mapped_column(Integer, default=0)
    proposed_at: Mapped[datetime | None]
    pick_reminded_at: Mapped[datetime | None]
    outcome_asked_at: Mapped[datetime | None]
    outcome_note: Mapped[str | None] = mapped_column(Text)


class Decision(Base, TenantMixin):
    __tablename__ = "decisions"
    __table_args__ = (
        Index(
            "uq_decisions_final",
            "candidate_id",
            unique=True,
            postgresql_where=text("type IN ('hire','reject') AND undone_at IS NULL"),
        ),
    )
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    hire_id: Mapped[str] = mapped_column(String(40), index=True)
    candidate_id: Mapped[str | None] = mapped_column(
        ForeignKey("candidates.id", ondelete="SET NULL")
    )
    type: Mapped[str] = mapped_column(String(20))
    from_status: Mapped[str] = mapped_column(String(30))
    decided_by: Mapped[str] = mapped_column(String(64))
    decided_by_name: Mapped[str] = mapped_column(String(120), default="")
    decided_at: Mapped[datetime] = mapped_column(server_default=func.now())
    approval_ref: Mapped[str | None] = mapped_column(String(64))
    start_date: Mapped[date | None] = mapped_column(Date)
    note: Mapped[str | None] = mapped_column(Text)
    undone_at: Mapped[datetime | None]
    onboarding_shared_at: Mapped[datetime | None]


class CandidateQuestion(Base, TenantMixin, TimestampMixin):
    __tablename__ = "candidate_questions"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    hire_id: Mapped[str] = mapped_column(String(40), index=True)
    candidate_id: Mapped[str] = mapped_column(
        ForeignKey("candidates.id", ondelete="CASCADE"), index=True
    )
    text: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="pending_owner")
    answer: Mapped[str | None] = mapped_column(Text)
    added_to_fact_sheet: Mapped[bool] = mapped_column(Boolean, default=False)
    asked_count: Mapped[int] = mapped_column(Integer, default=1)
    answered_at: Mapped[datetime | None]
    reminded_at: Mapped[datetime | None]


class Handoff(Base, TenantMixin, TimestampMixin):
    __tablename__ = "handoffs"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    hire_id: Mapped[str] = mapped_column(String(40), index=True)
    candidate_id: Mapped[str] = mapped_column(
        ForeignKey("candidates.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[str] = mapped_column(String(20), default="human_contact")
    message: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="open")
    answer: Mapped[str | None] = mapped_column(Text)
    answered_at: Mapped[datetime | None]
    reminded_at: Mapped[datetime | None]


class Note(Base, TenantMixin):
    __tablename__ = "notes"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    candidate_id: Mapped[str] = mapped_column(
        ForeignKey("candidates.id", ondelete="CASCADE"), index=True
    )
    author_id: Mapped[str] = mapped_column(String(64))
    author_name: Mapped[str] = mapped_column(String(120), default="")
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class PendingAction(Base, TenantMixin, TimestampMixin, VersionMixin):
    __tablename__ = "pending_actions"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    hire_id: Mapped[str | None] = mapped_column(String(40), index=True)
    action: Mapped[str] = mapped_column(String(30))
    approval_request_id: Mapped[str | None] = mapped_column(String(64), unique=True)
    summary: Mapped[str] = mapped_column(Text, default="")
    payload: Mapped[dict[str, Any]] = mapped_column(default=dict)
    required_power: Mapped[str | None] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default="pending")
    created_by: Mapped[str] = mapped_column(String(64), default="agent")
    decided_by: Mapped[str | None] = mapped_column(String(64))
    decided_by_name: Mapped[str | None] = mapped_column(String(120))
    decided_at: Mapped[datetime | None]
    executed_at: Mapped[datetime | None]
    reminders_sent: Mapped[int] = mapped_column(Integer, default=0)
    last_reminded_at: Mapped[datetime | None]


class ActivityItem(Base, TenantMixin):
    __tablename__ = "activity_items"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    hire_id: Mapped[str | None] = mapped_column(String(40), index=True)
    kind: Mapped[str] = mapped_column(String(40))
    summary: Mapped[str] = mapped_column(Text)
    actor: Mapped[str] = mapped_column(String(20))
    actor_id: Mapped[str | None] = mapped_column(String(64))
    actor_name: Mapped[str | None] = mapped_column(String(120))
    approval_ref: Mapped[str | None] = mapped_column(String(64))
    undoable_until: Mapped[datetime | None]
    undo: Mapped[dict[str, Any] | None]
    undone_at: Mapped[datetime | None]
    at: Mapped[datetime] = mapped_column(server_default=func.now(), index=True)


class Feedback(Base, TenantMixin):
    __tablename__ = "feedback"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    kind: Mapped[str] = mapped_column(String(30))
    hire_id: Mapped[str | None] = mapped_column(String(40))
    score: Mapped[int] = mapped_column(Integer)
    comment: Mapped[str | None] = mapped_column(Text)
    anonymous: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class AbuseReport(Base, TenantMixin, TimestampMixin):
    __tablename__ = "abuse_reports"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    hire_id: Mapped[str | None] = mapped_column(String(40), index=True)
    source: Mapped[str] = mapped_column(String(20), default="public")
    reporter_ref: Mapped[str | None] = mapped_column(String(80))
    reason: Mapped[str] = mapped_column(String(60))
    details: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="open")
    ops_note: Mapped[str | None] = mapped_column(Text)


class Export(Base, TenantMixin, TimestampMixin):
    __tablename__ = "exports"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    kind: Mapped[str] = mapped_column(String(30))
    hire_id: Mapped[str | None] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(20), default="pending")
    content: Mapped[bytes | None] = mapped_column(LargeBinary)
    content_type: Mapped[str] = mapped_column(String(60), default="text/csv")
    file_name: Mapped[str] = mapped_column(String(120), default="export.csv")
    requested_by: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[datetime | None]


class DailyCounter(Base, TenantMixin):
    __tablename__ = "daily_counters"
    scope_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    kind: Mapped[str] = mapped_column(String(30), primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    count: Mapped[int] = mapped_column(BigInteger, default=0)


class ProjectUsage(Base, TenantMixin):
    __tablename__ = "project_usage"
    __table_args__ = (
        UniqueConstraint("hire_id", "meter", "request_key"),
        Index("ix_project_usage_ready", "reported_at", "settled_at"),
    )
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    hire_id: Mapped[str] = mapped_column(ForeignKey("hire_projects.id", ondelete="CASCADE"))
    meter: Mapped[str] = mapped_column(String(20))
    request_key: Mapped[str] = mapped_column(String(64))
    quantity: Mapped[int]
    held_until: Mapped[datetime]
    settled_at: Mapped[datetime | None]
    reported_at: Mapped[datetime | None]
    report_quantity: Mapped[int] = mapped_column(default=0)


class OutboundMessage(Base, TenantMixin):
    __tablename__ = "outbound_messages"
    __table_args__ = (Index("ix_outbound_messages_status_due", "status", "not_before"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    hire_id: Mapped[str | None] = mapped_column(String(40), index=True)
    recipient: Mapped[str] = mapped_column(String(20))
    candidate_id: Mapped[str | None] = mapped_column(
        ForeignKey("candidates.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[str] = mapped_column(String(40))
    text: Mapped[str] = mapped_column(Text)
    buttons: Mapped[list[Any]] = mapped_column(default=list)
    urgent: Mapped[bool] = mapped_column(Boolean, default=False)
    sms_fallback: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(20), default="queued")
    not_before: Mapped[datetime | None]
    channel: Mapped[str | None] = mapped_column(String(20))
    error: Mapped[str | None] = mapped_column(String(300))
    sent_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class MemoryItem(Base, TenantMixin, TimestampMixin):
    __tablename__ = "memory_items"
    __table_args__ = (UniqueConstraint("business_id", "key"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    business_id: Mapped[str] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), index=True
    )
    key: Mapped[str] = mapped_column(String(60))
    value: Mapped[str] = mapped_column(String(500))
    external_ref: Mapped[str | None] = mapped_column(String(64))


class Payment(Base, TenantMixin, TimestampMixin):
    __tablename__ = "payments"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    business_id: Mapped[str] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), index=True
    )
    item: Mapped[str] = mapped_column(String(20))
    hire_id: Mapped[str | None] = mapped_column(String(40))
    amount_rial: Mapped[int] = mapped_column(BigInteger)
    provider: Mapped[str] = mapped_column(String(20))
    authority: Mapped[str | None] = mapped_column(String(80), unique=True)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    ref_id: Mapped[str | None] = mapped_column(String(80))
    created_by: Mapped[str] = mapped_column(String(64))
    paid_at: Mapped[datetime | None]


class OutboxEvent(Base):
    __tablename__ = "outbox"
    __table_args__ = (
        Index("ix_outbox_refused", "refused", postgresql_where=text("refused IS NOT NULL")),
    )
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    topic: Mapped[str] = mapped_column(String(80))
    key: Mapped[str] = mapped_column(String(80))
    payload: Mapped[bytes] = mapped_column(LargeBinary)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    published_at: Mapped[datetime | None] = mapped_column(index=True)
    # set aside: "entry", or "deletion" when it is about a person's erased or exported data
    refused: Mapped[str | None] = mapped_column(String(20))


class PoolEntry(Base, TenantMixin, TimestampMixin):
    __tablename__ = "pool_entries"
    __table_args__ = (UniqueConstraint("business_id", "candidate_id"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    business_id: Mapped[str] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), index=True
    )
    candidate_id: Mapped[str] = mapped_column(
        ForeignKey("candidates.id", ondelete="CASCADE"), index=True
    )
    source_hire_id: Mapped[str] = mapped_column(String(40))
    role_title: Mapped[str] = mapped_column(String(120), default="")
    city: Mapped[str | None] = mapped_column(String(60))
    band: Mapped[str | None] = mapped_column(String(20))
    consent_ref: Mapped[str] = mapped_column(String(64))
    joined_at: Mapped[datetime]
    expires_at: Mapped[datetime] = mapped_column(index=True)
    last_invited_hire_id: Mapped[str | None] = mapped_column(String(40))
    last_invited_at: Mapped[datetime | None]


class WebhookSubscription(Base, TenantMixin, TimestampMixin):
    __tablename__ = "webhook_subscriptions"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    business_id: Mapped[str] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), index=True
    )
    url: Mapped[str] = mapped_column(String(500))
    description: Mapped[str | None] = mapped_column(String(200))
    events: Mapped[list[Any]] = mapped_column(default=list)
    status: Mapped[str] = mapped_column(String(20), default="active")
    created_by: Mapped[str] = mapped_column(String(64))
    failures: Mapped[int] = mapped_column(Integer, default=0)
    last_delivery_at: Mapped[datetime | None]


class WebhookEvent(Base, TenantMixin):
    __tablename__ = "webhook_events"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    type: Mapped[str] = mapped_column(String(60))
    payload: Mapped[dict[str, Any]] = mapped_column(default=dict)
    fanned_out: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class WebhookDelivery(Base, TenantMixin):
    __tablename__ = "webhook_deliveries"
    __table_args__ = (UniqueConstraint("subscription_id", "event_id"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    subscription_id: Mapped[str] = mapped_column(
        ForeignKey("webhook_subscriptions.id", ondelete="CASCADE"), index=True
    )
    event_id: Mapped[str] = mapped_column(String(64))
    event_type: Mapped[str] = mapped_column(String(60))
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    next_attempt_at: Mapped[datetime] = mapped_column(server_default=func.now())
    last_status: Mapped[int | None] = mapped_column(Integer)
    last_error: Mapped[str | None] = mapped_column(String(300))
    delivered_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class FairnessCheck(Base):
    __tablename__ = "fairness_checks"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    run_at: Mapped[datetime] = mapped_column(server_default=func.now(), index=True)
    sampled: Mapped[int] = mapped_column(Integer)
    perturbations: Mapped[int] = mapped_column(Integer)
    flips: Mapped[int] = mapped_column(Integer)
    by_attribute: Mapped[dict[str, Any]] = mapped_column(default=dict)
    details: Mapped[list[Any]] = mapped_column(default=list)


class ProcessedEvent(Base):
    __tablename__ = "processed_events"
    consumer: Mapped[str] = mapped_column(String(60), primary_key=True)
    event_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    processed_at: Mapped[datetime] = mapped_column(server_default=func.now())


TENANT_TABLES = [t.name for t in Base.metadata.sorted_tables if "tenant_id" in t.columns]
