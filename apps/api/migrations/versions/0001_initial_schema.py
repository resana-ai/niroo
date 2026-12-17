from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TENANT_TABLES = (
    "abuse_reports",
    "activity_items",
    "assessments",
    "autonomy_settings",
    "availability",
    "business_members",
    "businesses",
    "candidate_questions",
    "candidates",
    "conversation_messages",
    "daily_counters",
    "decisions",
    "exports",
    "feedback",
    "handoffs",
    "hire_projects",
    "interviews",
    "job_ads",
    "message_templates",
    "notes",
    "own_channels",
    "pending_actions",
    "project_credits",
    "publications",
    "screening_sessions",
    "shortlist_items",
    "shortlists",
    "tracking_links",
)
TENANT_RULE = "tenant_id = current_setting('app.tenant_id', true) OR current_setting('app.tenant_id', true) = '__system__'"


def upgrade() -> None:
    op.create_table(
        "abuse_reports",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("hire_id", sa.String(length=40), nullable=True),
        sa.Column("source", sa.String(length=20), nullable=False),
        sa.Column("reporter_ref", sa.String(length=80), nullable=True),
        sa.Column("reason", sa.String(length=60), nullable=False),
        sa.Column("details", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("ops_note", sa.Text(), nullable=True),
        sa.Column("tenant_id", sa.String(length=40), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_abuse_reports")),
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_abuse_reports_hire_id"),
        "abuse_reports",
        ["hire_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_abuse_reports_tenant_id"),
        "abuse_reports",
        ["tenant_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_table(
        "activity_items",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("hire_id", sa.String(length=40), nullable=True),
        sa.Column("kind", sa.String(length=40), nullable=False),
        sa.Column("summary_fa", sa.Text(), nullable=False),
        sa.Column("actor", sa.String(length=20), nullable=False),
        sa.Column("actor_id", sa.String(length=64), nullable=True),
        sa.Column("actor_name", sa.String(length=120), nullable=True),
        sa.Column("approval_ref", sa.String(length=64), nullable=True),
        sa.Column("undoable_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("undo", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("undone_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("tenant_id", sa.String(length=40), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_activity_items")),
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_activity_items_at"), "activity_items", ["at"], unique=False, schema="niroo_api"
    )
    op.create_index(
        op.f("ix_activity_items_hire_id"),
        "activity_items",
        ["hire_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_activity_items_tenant_id"),
        "activity_items",
        ["tenant_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_table(
        "businesses",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("owner_user_id", sa.String(length=64), nullable=False),
        sa.Column("owner_name", sa.String(length=120), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("city", sa.String(length=60), nullable=False),
        sa.Column("area", sa.String(length=120), nullable=True),
        sa.Column("address", sa.String(length=300), nullable=True),
        sa.Column("industry", sa.String(length=30), nullable=False),
        sa.Column("size", sa.String(length=20), nullable=False),
        sa.Column("verified_phone", sa.Boolean(), nullable=False),
        sa.Column("timezone", sa.String(length=40), nullable=False),
        sa.Column("plan", sa.String(length=20), nullable=False),
        sa.Column("tone", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("calendar_connection_id", sa.String(length=64), nullable=True),
        sa.Column("retention_months", sa.Integer(), nullable=False),
        sa.Column("tenant_id", sa.String(length=40), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_businesses")),
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_businesses_owner_user_id"),
        "businesses",
        ["owner_user_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_businesses_tenant_id"),
        "businesses",
        ["tenant_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_table(
        "channel_links",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("resana_user_id", sa.String(length=64), nullable=False),
        sa.Column("display_name", sa.String(length=120), nullable=False),
        sa.Column("platform", sa.String(length=20), nullable=False),
        sa.Column("chat_ref", sa.String(length=120), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_channel_links")),
        sa.UniqueConstraint(
            "platform", "chat_ref", name=op.f("uq_channel_links_platform_chat_ref")
        ),
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_channel_links_resana_user_id"),
        "channel_links",
        ["resana_user_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_table(
        "daily_counters",
        sa.Column("scope_id", sa.String(length=40), nullable=False),
        sa.Column("kind", sa.String(length=30), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("count", sa.BigInteger(), nullable=False),
        sa.Column("tenant_id", sa.String(length=40), nullable=False),
        sa.PrimaryKeyConstraint("scope_id", "kind", "day", name=op.f("pk_daily_counters")),
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_daily_counters_tenant_id"),
        "daily_counters",
        ["tenant_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_table(
        "exports",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("kind", sa.String(length=30), nullable=False),
        sa.Column("hire_id", sa.String(length=40), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("content", sa.LargeBinary(), nullable=True),
        sa.Column("content_type", sa.String(length=60), nullable=False),
        sa.Column("file_name", sa.String(length=120), nullable=False),
        sa.Column("requested_by", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("tenant_id", sa.String(length=40), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_exports")),
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_exports_tenant_id"), "exports", ["tenant_id"], unique=False, schema="niroo_api"
    )
    op.create_table(
        "feedback",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("kind", sa.String(length=30), nullable=False),
        sa.Column("hire_id", sa.String(length=40), nullable=True),
        sa.Column("score", sa.Integer(), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("anonymous", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("tenant_id", sa.String(length=40), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_feedback")),
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_feedback_tenant_id"), "feedback", ["tenant_id"], unique=False, schema="niroo_api"
    )
    op.create_table(
        "link_tokens",
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("resana_user_id", sa.String(length=64), nullable=False),
        sa.Column("display_name", sa.String(length=120), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("token_hash", name=op.f("pk_link_tokens")),
        schema="niroo_api",
    )
    op.create_table(
        "outbox",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("topic", sa.String(length=80), nullable=False),
        sa.Column("key", sa.String(length=80), nullable=False),
        sa.Column("payload", sa.LargeBinary(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_outbox")),
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_outbox_published_at"), "outbox", ["published_at"], unique=False, schema="niroo_api"
    )
    op.create_table(
        "pending_actions",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("hire_id", sa.String(length=40), nullable=True),
        sa.Column("action", sa.String(length=30), nullable=False),
        sa.Column("approval_request_id", sa.String(length=64), nullable=True),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("required_power", sa.String(length=20), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("created_by", sa.String(length=64), nullable=False),
        sa.Column("decided_by", sa.String(length=64), nullable=True),
        sa.Column("decided_by_name", sa.String(length=120), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("executed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reminders_sent", sa.Integer(), nullable=False),
        sa.Column("last_reminded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("tenant_id", sa.String(length=40), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_pending_actions")),
        sa.UniqueConstraint(
            "approval_request_id", name=op.f("uq_pending_actions_approval_request_id")
        ),
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_pending_actions_hire_id"),
        "pending_actions",
        ["hire_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_pending_actions_tenant_id"),
        "pending_actions",
        ["tenant_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_table(
        "processed_events",
        sa.Column("consumer", sa.String(length=60), nullable=False),
        sa.Column("event_id", sa.String(length=64), nullable=False),
        sa.Column(
            "processed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("consumer", "event_id", name=op.f("pk_processed_events")),
        schema="niroo_api",
    )
    op.create_table(
        "autonomy_settings",
        sa.Column("business_id", sa.String(length=40), nullable=False),
        sa.Column("profile", sa.String(length=40), nullable=False),
        sa.Column("auto_actions", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("daily_caps", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("quiet_hours", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("tenant_id", sa.String(length=40), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["business_id"],
            ["niroo_api.businesses.id"],
            name=op.f("fk_autonomy_settings_business_id_businesses"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("business_id", name=op.f("pk_autonomy_settings")),
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_autonomy_settings_tenant_id"),
        "autonomy_settings",
        ["tenant_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_table(
        "availability",
        sa.Column("business_id", sa.String(length=40), nullable=False),
        sa.Column("weekly_slots", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("exceptions", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("timezone", sa.String(length=40), nullable=False),
        sa.Column("session_minutes", sa.Integer(), nullable=False),
        sa.Column("gap_minutes", sa.Integer(), nullable=False),
        sa.Column("source_text", sa.Text(), nullable=True),
        sa.Column("tenant_id", sa.String(length=40), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["business_id"],
            ["niroo_api.businesses.id"],
            name=op.f("fk_availability_business_id_businesses"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("business_id", name=op.f("pk_availability")),
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_availability_tenant_id"),
        "availability",
        ["tenant_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_table(
        "business_members",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("business_id", sa.String(length=40), nullable=False),
        sa.Column("resana_user_id", sa.String(length=64), nullable=True),
        sa.Column("display_name", sa.String(length=120), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("powers", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("invite_token_hash", sa.String(length=64), nullable=True),
        sa.Column("invite_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("agents_delegation_id", sa.String(length=64), nullable=True),
        sa.Column("preferred_channel", sa.String(length=20), nullable=False),
        sa.Column("quiet_start", sa.String(length=5), nullable=False),
        sa.Column("quiet_end", sa.String(length=5), nullable=False),
        sa.Column("digest_enabled", sa.Boolean(), nullable=False),
        sa.Column("digest_at", sa.String(length=5), nullable=False),
        sa.Column("tenant_id", sa.String(length=40), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["business_id"],
            ["niroo_api.businesses.id"],
            name=op.f("fk_business_members_business_id_businesses"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_business_members")),
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_business_members_business_id"),
        "business_members",
        ["business_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_business_members_invite_token_hash"),
        "business_members",
        ["invite_token_hash"],
        unique=False,
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_business_members_resana_user_id"),
        "business_members",
        ["resana_user_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_business_members_tenant_id"),
        "business_members",
        ["tenant_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_index(
        "uq_business_members_user",
        "business_members",
        ["business_id", "resana_user_id"],
        unique=True,
        schema="niroo_api",
        postgresql_where=sa.text("resana_user_id IS NOT NULL AND status <> 'removed'"),
    )
    op.create_table(
        "hire_projects",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("business_id", sa.String(length=40), nullable=False),
        sa.Column("role_title", sa.String(length=120), nullable=False),
        sa.Column("state", sa.String(length=40), nullable=False),
        sa.Column("paused_from", sa.String(length=40), nullable=True),
        sa.Column("outcome", sa.String(length=30), nullable=True),
        sa.Column("headcount", sa.Integer(), nullable=False),
        sa.Column("hired_count", sa.Integer(), nullable=False),
        sa.Column("industry", sa.String(length=30), nullable=False),
        sa.Column("needs", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("intake", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("salary_suggestion", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("show_salary", sa.Boolean(), nullable=False),
        sa.Column("shortlist_size", sa.Integer(), nullable=False),
        sa.Column("shortlist_quorum", sa.Integer(), nullable=False),
        sa.Column("daily_caps", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("collecting", sa.Boolean(), nullable=False),
        sa.Column("channel_origin", sa.String(length=20), nullable=False),
        sa.Column("created_by", sa.String(length=64), nullable=False),
        sa.Column("agent_run_id", sa.String(length=64), nullable=True),
        sa.Column("resana_job_id", sa.String(length=64), nullable=True),
        sa.Column("credit_id", sa.String(length=40), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("shortlist_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expiry_warned_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("refund_checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("survey_sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("tenant_id", sa.String(length=40), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["business_id"],
            ["niroo_api.businesses.id"],
            name=op.f("fk_hire_projects_business_id_businesses"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_hire_projects")),
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_hire_projects_business_id"),
        "hire_projects",
        ["business_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_index(
        "ix_hire_projects_business_state",
        "hire_projects",
        ["business_id", "state"],
        unique=False,
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_hire_projects_expires_at"),
        "hire_projects",
        ["expires_at"],
        unique=False,
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_hire_projects_tenant_id"),
        "hire_projects",
        ["tenant_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_table(
        "message_templates",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("business_id", sa.String(length=40), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("locale", sa.String(length=5), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("approved_for_auto", sa.Boolean(), nullable=False),
        sa.Column("tenant_id", sa.String(length=40), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["business_id"],
            ["niroo_api.businesses.id"],
            name=op.f("fk_message_templates_business_id_businesses"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_message_templates")),
        sa.UniqueConstraint(
            "business_id",
            "kind",
            "locale",
            name=op.f("uq_message_templates_business_id_kind_locale"),
        ),
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_message_templates_business_id"),
        "message_templates",
        ["business_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_message_templates_tenant_id"),
        "message_templates",
        ["tenant_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_table(
        "own_channels",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("business_id", sa.String(length=40), nullable=False),
        sa.Column("platform", sa.String(length=20), nullable=False),
        sa.Column("handle", sa.String(length=120), nullable=False),
        sa.Column("title", sa.String(length=120), nullable=False),
        sa.Column("connection_id", sa.String(length=64), nullable=True),
        sa.Column("bot_is_admin", sa.Boolean(), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("tenant_id", sa.String(length=40), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["business_id"],
            ["niroo_api.businesses.id"],
            name=op.f("fk_own_channels_business_id_businesses"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_own_channels")),
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_own_channels_business_id"),
        "own_channels",
        ["business_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_own_channels_tenant_id"),
        "own_channels",
        ["tenant_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_table(
        "project_credits",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("business_id", sa.String(length=40), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("checkout_session_id", sa.String(length=64), nullable=True),
        sa.Column("invoice_ref", sa.String(length=64), nullable=True),
        sa.Column("hire_id", sa.String(length=40), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("tenant_id", sa.String(length=40), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["business_id"],
            ["niroo_api.businesses.id"],
            name=op.f("fk_project_credits_business_id_businesses"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_project_credits")),
        sa.UniqueConstraint(
            "checkout_session_id", name=op.f("uq_project_credits_checkout_session_id")
        ),
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_project_credits_business_id"),
        "project_credits",
        ["business_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_project_credits_tenant_id"),
        "project_credits",
        ["tenant_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_table(
        "candidates",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("hire_id", sa.String(length=40), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("display_name", sa.String(length=80), nullable=False),
        sa.Column("search_text", sa.String(length=300), nullable=False),
        sa.Column("phone_e164", sa.String(length=20), nullable=True),
        sa.Column("phone_hash", sa.String(length=64), nullable=True),
        sa.Column("channel", sa.String(length=20), nullable=False),
        sa.Column("channel_identity_ref", sa.String(length=120), nullable=True),
        sa.Column("conversation_ref", sa.String(length=160), nullable=True),
        sa.Column("source", sa.String(length=40), nullable=False),
        sa.Column("tracking_link_id", sa.String(length=40), nullable=True),
        sa.Column("cv_file_key", sa.String(length=200), nullable=True),
        sa.Column("cv_file_name", sa.String(length=200), nullable=True),
        sa.Column("extraction", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("resana_application_id", sa.String(length=64), nullable=True),
        sa.Column("consent_ref", sa.String(length=64), nullable=True),
        sa.Column("consent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("band", sa.String(length=20), nullable=True),
        sa.Column("score", sa.Float(), nullable=True),
        sa.Column("assessment_pending", sa.Boolean(), nullable=False),
        sa.Column("added_by", sa.String(length=20), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=True),
        sa.Column("token_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("unsubscribed", sa.Boolean(), nullable=False),
        sa.Column("last_message_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reviewing_sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("retention_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("tenant_id", sa.String(length=40), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["hire_id"],
            ["niroo_api.hire_projects.id"],
            name=op.f("fk_candidates_hire_id_hire_projects"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_candidates")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_candidates_token_hash")),
        schema="niroo_api",
    )
    op.create_index(
        "ix_candidates_hire_status",
        "candidates",
        ["hire_id", "status"],
        unique=False,
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_candidates_tenant_id"),
        "candidates",
        ["tenant_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_index(
        "uq_candidates_identity",
        "candidates",
        ["tenant_id", "hire_id", "channel_identity_ref"],
        unique=True,
        schema="niroo_api",
        postgresql_where=sa.text("channel_identity_ref IS NOT NULL"),
    )
    op.create_index(
        "uq_candidates_phone",
        "candidates",
        ["tenant_id", "hire_id", "phone_hash"],
        unique=True,
        schema="niroo_api",
        postgresql_where=sa.text("phone_hash IS NOT NULL"),
    )
    op.create_table(
        "job_ads",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("hire_id", sa.String(length=40), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("fact_sheet", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("variants", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("options", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("screening_questions", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("change_note", sa.String(length=200), nullable=True),
        sa.Column("approved_by", sa.String(length=64), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("tenant_id", sa.String(length=40), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["hire_id"],
            ["niroo_api.hire_projects.id"],
            name=op.f("fk_job_ads_hire_id_hire_projects"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_job_ads")),
        sa.UniqueConstraint("hire_id", "version", name=op.f("uq_job_ads_hire_id_version")),
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_job_ads_hire_id"), "job_ads", ["hire_id"], unique=False, schema="niroo_api"
    )
    op.create_index(
        op.f("ix_job_ads_tenant_id"), "job_ads", ["tenant_id"], unique=False, schema="niroo_api"
    )
    op.create_table(
        "publications",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("hire_id", sa.String(length=40), nullable=False),
        sa.Column("channel", sa.String(length=40), nullable=False),
        sa.Column("mode", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("url", sa.String(length=400), nullable=True),
        sa.Column("tracking_code", sa.String(length=20), nullable=True),
        sa.Column("guide", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("stats", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("error", sa.String(length=300), nullable=True),
        sa.Column("posted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("removed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reminded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("tenant_id", sa.String(length=40), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["hire_id"],
            ["niroo_api.hire_projects.id"],
            name=op.f("fk_publications_hire_id_hire_projects"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_publications")),
        sa.UniqueConstraint("hire_id", "channel", name=op.f("uq_publications_hire_id_channel")),
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_publications_hire_id"),
        "publications",
        ["hire_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_publications_tenant_id"),
        "publications",
        ["tenant_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_table(
        "shortlists",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("hire_id", sa.String(length=40), nullable=False),
        sa.Column(
            "generated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("screened_count", sa.Integer(), nullable=False),
        sa.Column("rest_summary", sa.Text(), nullable=False),
        sa.Column("insufficient", sa.Boolean(), nullable=False),
        sa.Column("suggestions", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("incremental", sa.Boolean(), nullable=False),
        sa.Column("approval_request_id", sa.String(length=64), nullable=True),
        sa.Column("playbook_version", sa.String(length=40), nullable=False),
        sa.Column("tenant_id", sa.String(length=40), nullable=False),
        sa.ForeignKeyConstraint(
            ["hire_id"],
            ["niroo_api.hire_projects.id"],
            name=op.f("fk_shortlists_hire_id_hire_projects"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_shortlists")),
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_shortlists_hire_id"), "shortlists", ["hire_id"], unique=False, schema="niroo_api"
    )
    op.create_index(
        op.f("ix_shortlists_tenant_id"),
        "shortlists",
        ["tenant_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_table(
        "tracking_links",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("hire_id", sa.String(length=40), nullable=False),
        sa.Column("publication_id", sa.String(length=40), nullable=True),
        sa.Column("code", sa.String(length=20), nullable=False),
        sa.Column("kind", sa.String(length=30), nullable=False),
        sa.Column("channel", sa.String(length=40), nullable=False),
        sa.Column("clicks", sa.Integer(), nullable=False),
        sa.Column("starts", sa.Integer(), nullable=False),
        sa.Column("completions", sa.Integer(), nullable=False),
        sa.Column("tenant_id", sa.String(length=40), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["hire_id"],
            ["niroo_api.hire_projects.id"],
            name=op.f("fk_tracking_links_hire_id_hire_projects"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tracking_links")),
        sa.UniqueConstraint("code", name=op.f("uq_tracking_links_code")),
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_tracking_links_hire_id"),
        "tracking_links",
        ["hire_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_tracking_links_tenant_id"),
        "tracking_links",
        ["tenant_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_table(
        "assessments",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("candidate_id", sa.String(length=40), nullable=False),
        sa.Column("hire_id", sa.String(length=40), nullable=False),
        sa.Column("criteria", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("reasons", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("concerns", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("match_score", sa.Float(), nullable=False),
        sa.Column("band", sa.String(length=20), nullable=False),
        sa.Column("model_version", sa.String(length=80), nullable=False),
        sa.Column("prompt_version", sa.String(length=120), nullable=False),
        sa.Column("tenant_id", sa.String(length=40), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["candidate_id"],
            ["niroo_api.candidates.id"],
            name=op.f("fk_assessments_candidate_id_candidates"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_assessments")),
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_assessments_candidate_id"),
        "assessments",
        ["candidate_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_assessments_hire_id"), "assessments", ["hire_id"], unique=False, schema="niroo_api"
    )
    op.create_index(
        op.f("ix_assessments_tenant_id"),
        "assessments",
        ["tenant_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_table(
        "candidate_questions",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("hire_id", sa.String(length=40), nullable=False),
        sa.Column("candidate_id", sa.String(length=40), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("answer", sa.Text(), nullable=True),
        sa.Column("added_to_fact_sheet", sa.Boolean(), nullable=False),
        sa.Column("asked_count", sa.Integer(), nullable=False),
        sa.Column("answered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reminded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("tenant_id", sa.String(length=40), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["candidate_id"],
            ["niroo_api.candidates.id"],
            name=op.f("fk_candidate_questions_candidate_id_candidates"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_candidate_questions")),
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_candidate_questions_candidate_id"),
        "candidate_questions",
        ["candidate_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_candidate_questions_hire_id"),
        "candidate_questions",
        ["hire_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_candidate_questions_tenant_id"),
        "candidate_questions",
        ["tenant_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_table(
        "conversation_messages",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("candidate_id", sa.String(length=40), nullable=False),
        sa.Column("direction", sa.String(length=4), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("from_voice", sa.Boolean(), nullable=False),
        sa.Column("audio_file_key", sa.String(length=200), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("tenant_id", sa.String(length=40), nullable=False),
        sa.ForeignKeyConstraint(
            ["candidate_id"],
            ["niroo_api.candidates.id"],
            name=op.f("fk_conversation_messages_candidate_id_candidates"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_conversation_messages")),
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_conversation_messages_candidate_id"),
        "conversation_messages",
        ["candidate_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_conversation_messages_tenant_id"),
        "conversation_messages",
        ["tenant_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_table(
        "decisions",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("hire_id", sa.String(length=40), nullable=False),
        sa.Column("candidate_id", sa.String(length=40), nullable=True),
        sa.Column("type", sa.String(length=20), nullable=False),
        sa.Column("from_status", sa.String(length=30), nullable=False),
        sa.Column("decided_by", sa.String(length=64), nullable=False),
        sa.Column("decided_by_name", sa.String(length=120), nullable=False),
        sa.Column(
            "decided_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("approval_ref", sa.String(length=64), nullable=True),
        sa.Column("start_date", sa.Date(), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("undone_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("tenant_id", sa.String(length=40), nullable=False),
        sa.ForeignKeyConstraint(
            ["candidate_id"],
            ["niroo_api.candidates.id"],
            name=op.f("fk_decisions_candidate_id_candidates"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_decisions")),
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_decisions_hire_id"), "decisions", ["hire_id"], unique=False, schema="niroo_api"
    )
    op.create_index(
        op.f("ix_decisions_tenant_id"), "decisions", ["tenant_id"], unique=False, schema="niroo_api"
    )
    op.create_index(
        "uq_decisions_final",
        "decisions",
        ["candidate_id"],
        unique=True,
        schema="niroo_api",
        postgresql_where=sa.text("type IN ('hire','reject') AND undone_at IS NULL"),
    )
    op.create_table(
        "handoffs",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("hire_id", sa.String(length=40), nullable=False),
        sa.Column("candidate_id", sa.String(length=40), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("answer", sa.Text(), nullable=True),
        sa.Column("answered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reminded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("tenant_id", sa.String(length=40), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["candidate_id"],
            ["niroo_api.candidates.id"],
            name=op.f("fk_handoffs_candidate_id_candidates"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_handoffs")),
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_handoffs_candidate_id"),
        "handoffs",
        ["candidate_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_handoffs_hire_id"), "handoffs", ["hire_id"], unique=False, schema="niroo_api"
    )
    op.create_index(
        op.f("ix_handoffs_tenant_id"), "handoffs", ["tenant_id"], unique=False, schema="niroo_api"
    )
    op.create_table(
        "interviews",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("business_id", sa.String(length=40), nullable=False),
        sa.Column("hire_id", sa.String(length=40), nullable=False),
        sa.Column("candidate_id", sa.String(length=40), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("place", sa.String(length=300), nullable=True),
        sa.Column("meeting_url", sa.String(length=300), nullable=True),
        sa.Column("calendar_event_id", sa.String(length=120), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("proposed_slots", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("reminders", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("reschedule_count", sa.Integer(), nullable=False),
        sa.Column("proposed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("pick_reminded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("outcome_asked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("outcome_note", sa.Text(), nullable=True),
        sa.Column("tenant_id", sa.String(length=40), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["candidate_id"],
            ["niroo_api.candidates.id"],
            name=op.f("fk_interviews_candidate_id_candidates"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["hire_id"],
            ["niroo_api.hire_projects.id"],
            name=op.f("fk_interviews_hire_id_hire_projects"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_interviews")),
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_interviews_business_id"),
        "interviews",
        ["business_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_index(
        "ix_interviews_business_start",
        "interviews",
        ["business_id", "starts_at"],
        unique=False,
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_interviews_candidate_id"),
        "interviews",
        ["candidate_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_interviews_hire_id"), "interviews", ["hire_id"], unique=False, schema="niroo_api"
    )
    op.create_index(
        op.f("ix_interviews_tenant_id"),
        "interviews",
        ["tenant_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_table(
        "notes",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("candidate_id", sa.String(length=40), nullable=False),
        sa.Column("author_id", sa.String(length=64), nullable=False),
        sa.Column("author_name", sa.String(length=120), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("tenant_id", sa.String(length=40), nullable=False),
        sa.ForeignKeyConstraint(
            ["candidate_id"],
            ["niroo_api.candidates.id"],
            name=op.f("fk_notes_candidate_id_candidates"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_notes")),
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_notes_candidate_id"), "notes", ["candidate_id"], unique=False, schema="niroo_api"
    )
    op.create_index(
        op.f("ix_notes_tenant_id"), "notes", ["tenant_id"], unique=False, schema="niroo_api"
    )
    op.create_table(
        "screening_sessions",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("candidate_id", sa.String(length=40), nullable=False),
        sa.Column("channel", sa.String(length=20), nullable=False),
        sa.Column("state", sa.String(length=20), nullable=False),
        sa.Column("step", sa.String(length=30), nullable=False),
        sa.Column("current_index", sa.Integer(), nullable=False),
        sa.Column("followed_up", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("answers", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("ad_version", sa.Integer(), nullable=False),
        sa.Column("handoff_requested", sa.Boolean(), nullable=False),
        sa.Column("consent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reminded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("tenant_id", sa.String(length=40), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["candidate_id"],
            ["niroo_api.candidates.id"],
            name=op.f("fk_screening_sessions_candidate_id_candidates"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_screening_sessions")),
        sa.UniqueConstraint("candidate_id", name=op.f("uq_screening_sessions_candidate_id")),
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_screening_sessions_tenant_id"),
        "screening_sessions",
        ["tenant_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_table(
        "shortlist_items",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("shortlist_id", sa.String(length=40), nullable=False),
        sa.Column("hire_id", sa.String(length=40), nullable=False),
        sa.Column("candidate_id", sa.String(length=40), nullable=False),
        sa.Column("rank", sa.Integer(), nullable=False),
        sa.Column("reasons", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("concerns", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("band", sa.String(length=20), nullable=False),
        sa.Column("owner_choice", sa.String(length=20), nullable=True),
        sa.Column("choice_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("choice_by", sa.String(length=64), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("tenant_id", sa.String(length=40), nullable=False),
        sa.ForeignKeyConstraint(
            ["candidate_id"],
            ["niroo_api.candidates.id"],
            name=op.f("fk_shortlist_items_candidate_id_candidates"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["shortlist_id"],
            ["niroo_api.shortlists.id"],
            name=op.f("fk_shortlist_items_shortlist_id_shortlists"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_shortlist_items")),
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_shortlist_items_candidate_id"),
        "shortlist_items",
        ["candidate_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_shortlist_items_hire_id"),
        "shortlist_items",
        ["hire_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_shortlist_items_shortlist_id"),
        "shortlist_items",
        ["shortlist_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_shortlist_items_tenant_id"),
        "shortlist_items",
        ["tenant_id"],
        unique=False,
        schema="niroo_api",
    )
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    op.execute(
        "ALTER TABLE niroo_api.interviews ADD CONSTRAINT ex_interviews_no_overlap "
        "EXCLUDE USING gist (business_id WITH =, tstzrange(starts_at, ends_at) WITH &&) "
        "WHERE (status IN ('scheduled', 'confirmed'))"
    )
    for table in TENANT_TABLES:
        op.execute(f"ALTER TABLE niroo_api.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE niroo_api.{table} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY tenant_isolation ON niroo_api.{table} USING ({TENANT_RULE}) WITH CHECK ({TENANT_RULE})"
        )


def downgrade() -> None:
    for table in TENANT_TABLES:
        op.execute(f"DROP POLICY IF EXISTS tenant_isolation ON niroo_api.{table}")
    op.execute(
        "ALTER TABLE niroo_api.interviews DROP CONSTRAINT IF EXISTS ex_interviews_no_overlap"
    )
    op.drop_index(
        op.f("ix_shortlist_items_tenant_id"), table_name="shortlist_items", schema="niroo_api"
    )
    op.drop_index(
        op.f("ix_shortlist_items_shortlist_id"), table_name="shortlist_items", schema="niroo_api"
    )
    op.drop_index(
        op.f("ix_shortlist_items_hire_id"), table_name="shortlist_items", schema="niroo_api"
    )
    op.drop_index(
        op.f("ix_shortlist_items_candidate_id"), table_name="shortlist_items", schema="niroo_api"
    )
    op.drop_table("shortlist_items", schema="niroo_api")
    op.drop_index(
        op.f("ix_screening_sessions_tenant_id"), table_name="screening_sessions", schema="niroo_api"
    )
    op.drop_table("screening_sessions", schema="niroo_api")
    op.drop_index(op.f("ix_notes_tenant_id"), table_name="notes", schema="niroo_api")
    op.drop_index(op.f("ix_notes_candidate_id"), table_name="notes", schema="niroo_api")
    op.drop_table("notes", schema="niroo_api")
    op.drop_index(op.f("ix_interviews_tenant_id"), table_name="interviews", schema="niroo_api")
    op.drop_index(op.f("ix_interviews_hire_id"), table_name="interviews", schema="niroo_api")
    op.drop_index(op.f("ix_interviews_candidate_id"), table_name="interviews", schema="niroo_api")
    op.drop_index("ix_interviews_business_start", table_name="interviews", schema="niroo_api")
    op.drop_index(op.f("ix_interviews_business_id"), table_name="interviews", schema="niroo_api")
    op.drop_table("interviews", schema="niroo_api")
    op.drop_index(op.f("ix_handoffs_tenant_id"), table_name="handoffs", schema="niroo_api")
    op.drop_index(op.f("ix_handoffs_hire_id"), table_name="handoffs", schema="niroo_api")
    op.drop_index(op.f("ix_handoffs_candidate_id"), table_name="handoffs", schema="niroo_api")
    op.drop_table("handoffs", schema="niroo_api")
    op.drop_index(
        "uq_decisions_final",
        table_name="decisions",
        schema="niroo_api",
        postgresql_where=sa.text("type IN ('hire','reject') AND undone_at IS NULL"),
    )
    op.drop_index(op.f("ix_decisions_tenant_id"), table_name="decisions", schema="niroo_api")
    op.drop_index(op.f("ix_decisions_hire_id"), table_name="decisions", schema="niroo_api")
    op.drop_table("decisions", schema="niroo_api")
    op.drop_index(
        op.f("ix_conversation_messages_tenant_id"),
        table_name="conversation_messages",
        schema="niroo_api",
    )
    op.drop_index(
        op.f("ix_conversation_messages_candidate_id"),
        table_name="conversation_messages",
        schema="niroo_api",
    )
    op.drop_table("conversation_messages", schema="niroo_api")
    op.drop_index(
        op.f("ix_candidate_questions_tenant_id"),
        table_name="candidate_questions",
        schema="niroo_api",
    )
    op.drop_index(
        op.f("ix_candidate_questions_hire_id"), table_name="candidate_questions", schema="niroo_api"
    )
    op.drop_index(
        op.f("ix_candidate_questions_candidate_id"),
        table_name="candidate_questions",
        schema="niroo_api",
    )
    op.drop_table("candidate_questions", schema="niroo_api")
    op.drop_index(op.f("ix_assessments_tenant_id"), table_name="assessments", schema="niroo_api")
    op.drop_index(op.f("ix_assessments_hire_id"), table_name="assessments", schema="niroo_api")
    op.drop_index(op.f("ix_assessments_candidate_id"), table_name="assessments", schema="niroo_api")
    op.drop_table("assessments", schema="niroo_api")
    op.drop_index(
        op.f("ix_tracking_links_tenant_id"), table_name="tracking_links", schema="niroo_api"
    )
    op.drop_index(
        op.f("ix_tracking_links_hire_id"), table_name="tracking_links", schema="niroo_api"
    )
    op.drop_table("tracking_links", schema="niroo_api")
    op.drop_index(op.f("ix_shortlists_tenant_id"), table_name="shortlists", schema="niroo_api")
    op.drop_index(op.f("ix_shortlists_hire_id"), table_name="shortlists", schema="niroo_api")
    op.drop_table("shortlists", schema="niroo_api")
    op.drop_index(op.f("ix_publications_tenant_id"), table_name="publications", schema="niroo_api")
    op.drop_index(op.f("ix_publications_hire_id"), table_name="publications", schema="niroo_api")
    op.drop_table("publications", schema="niroo_api")
    op.drop_index(op.f("ix_job_ads_tenant_id"), table_name="job_ads", schema="niroo_api")
    op.drop_index(op.f("ix_job_ads_hire_id"), table_name="job_ads", schema="niroo_api")
    op.drop_table("job_ads", schema="niroo_api")
    op.drop_index(
        "uq_candidates_phone",
        table_name="candidates",
        schema="niroo_api",
        postgresql_where=sa.text("phone_hash IS NOT NULL"),
    )
    op.drop_index(
        "uq_candidates_identity",
        table_name="candidates",
        schema="niroo_api",
        postgresql_where=sa.text("channel_identity_ref IS NOT NULL"),
    )
    op.drop_index(op.f("ix_candidates_tenant_id"), table_name="candidates", schema="niroo_api")
    op.drop_index("ix_candidates_hire_status", table_name="candidates", schema="niroo_api")
    op.drop_table("candidates", schema="niroo_api")
    op.drop_index(
        op.f("ix_project_credits_tenant_id"), table_name="project_credits", schema="niroo_api"
    )
    op.drop_index(
        op.f("ix_project_credits_business_id"), table_name="project_credits", schema="niroo_api"
    )
    op.drop_table("project_credits", schema="niroo_api")
    op.drop_index(op.f("ix_own_channels_tenant_id"), table_name="own_channels", schema="niroo_api")
    op.drop_index(
        op.f("ix_own_channels_business_id"), table_name="own_channels", schema="niroo_api"
    )
    op.drop_table("own_channels", schema="niroo_api")
    op.drop_index(
        op.f("ix_message_templates_tenant_id"), table_name="message_templates", schema="niroo_api"
    )
    op.drop_index(
        op.f("ix_message_templates_business_id"), table_name="message_templates", schema="niroo_api"
    )
    op.drop_table("message_templates", schema="niroo_api")
    op.drop_index(
        op.f("ix_hire_projects_tenant_id"), table_name="hire_projects", schema="niroo_api"
    )
    op.drop_index(
        op.f("ix_hire_projects_expires_at"), table_name="hire_projects", schema="niroo_api"
    )
    op.drop_index("ix_hire_projects_business_state", table_name="hire_projects", schema="niroo_api")
    op.drop_index(
        op.f("ix_hire_projects_business_id"), table_name="hire_projects", schema="niroo_api"
    )
    op.drop_table("hire_projects", schema="niroo_api")
    op.drop_index(
        "uq_business_members_user",
        table_name="business_members",
        schema="niroo_api",
        postgresql_where=sa.text("resana_user_id IS NOT NULL AND status <> 'removed'"),
    )
    op.drop_index(
        op.f("ix_business_members_tenant_id"), table_name="business_members", schema="niroo_api"
    )
    op.drop_index(
        op.f("ix_business_members_resana_user_id"),
        table_name="business_members",
        schema="niroo_api",
    )
    op.drop_index(
        op.f("ix_business_members_invite_token_hash"),
        table_name="business_members",
        schema="niroo_api",
    )
    op.drop_index(
        op.f("ix_business_members_business_id"), table_name="business_members", schema="niroo_api"
    )
    op.drop_table("business_members", schema="niroo_api")
    op.drop_index(op.f("ix_availability_tenant_id"), table_name="availability", schema="niroo_api")
    op.drop_table("availability", schema="niroo_api")
    op.drop_index(
        op.f("ix_autonomy_settings_tenant_id"), table_name="autonomy_settings", schema="niroo_api"
    )
    op.drop_table("autonomy_settings", schema="niroo_api")
    op.drop_table("processed_events", schema="niroo_api")
    op.drop_index(
        op.f("ix_pending_actions_tenant_id"), table_name="pending_actions", schema="niroo_api"
    )
    op.drop_index(
        op.f("ix_pending_actions_hire_id"), table_name="pending_actions", schema="niroo_api"
    )
    op.drop_table("pending_actions", schema="niroo_api")
    op.drop_index(op.f("ix_outbox_published_at"), table_name="outbox", schema="niroo_api")
    op.drop_table("outbox", schema="niroo_api")
    op.drop_table("link_tokens", schema="niroo_api")
    op.drop_index(op.f("ix_feedback_tenant_id"), table_name="feedback", schema="niroo_api")
    op.drop_table("feedback", schema="niroo_api")
    op.drop_index(op.f("ix_exports_tenant_id"), table_name="exports", schema="niroo_api")
    op.drop_table("exports", schema="niroo_api")
    op.drop_index(
        op.f("ix_daily_counters_tenant_id"), table_name="daily_counters", schema="niroo_api"
    )
    op.drop_table("daily_counters", schema="niroo_api")
    op.drop_index(
        op.f("ix_channel_links_resana_user_id"), table_name="channel_links", schema="niroo_api"
    )
    op.drop_table("channel_links", schema="niroo_api")
    op.drop_index(op.f("ix_businesses_tenant_id"), table_name="businesses", schema="niroo_api")
    op.drop_index(op.f("ix_businesses_owner_user_id"), table_name="businesses", schema="niroo_api")
    op.drop_table("businesses", schema="niroo_api")
    op.drop_index(
        op.f("ix_activity_items_tenant_id"), table_name="activity_items", schema="niroo_api"
    )
    op.drop_index(
        op.f("ix_activity_items_hire_id"), table_name="activity_items", schema="niroo_api"
    )
    op.drop_index(op.f("ix_activity_items_at"), table_name="activity_items", schema="niroo_api")
    op.drop_table("activity_items", schema="niroo_api")
    op.drop_index(
        op.f("ix_abuse_reports_tenant_id"), table_name="abuse_reports", schema="niroo_api"
    )
    op.drop_index(op.f("ix_abuse_reports_hire_id"), table_name="abuse_reports", schema="niroo_api")
    op.drop_table("abuse_reports", schema="niroo_api")
