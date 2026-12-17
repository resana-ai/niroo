from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "outbound_messages",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("hire_id", sa.String(length=40), nullable=True),
        sa.Column("recipient", sa.String(length=20), nullable=False),
        sa.Column("candidate_id", sa.String(length=40), nullable=True),
        sa.Column("kind", sa.String(length=40), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("buttons", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("urgent", sa.Boolean(), nullable=False),
        sa.Column("sms_fallback", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("not_before", sa.DateTime(timezone=True), nullable=True),
        sa.Column("channel", sa.String(length=20), nullable=True),
        sa.Column("error", sa.String(length=300), nullable=True),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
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
            name=op.f("fk_outbound_messages_candidate_id_candidates"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_outbound_messages")),
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_outbound_messages_candidate_id"),
        "outbound_messages",
        ["candidate_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_outbound_messages_hire_id"),
        "outbound_messages",
        ["hire_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_index(
        "ix_outbound_messages_status_due",
        "outbound_messages",
        ["status", "not_before"],
        unique=False,
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_outbound_messages_tenant_id"),
        "outbound_messages",
        ["tenant_id"],
        unique=False,
        schema="niroo_api",
    )
    op.execute("ALTER TABLE niroo_api.outbound_messages ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE niroo_api.outbound_messages FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY tenant_isolation ON niroo_api.outbound_messages USING "
        "(tenant_id = current_setting('app.tenant_id', true) OR current_setting('app.tenant_id', true) = '__system__') WITH CHECK "
        "(tenant_id = current_setting('app.tenant_id', true) OR current_setting('app.tenant_id', true) = '__system__')"
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_outbound_messages_tenant_id"), table_name="outbound_messages", schema="niroo_api"
    )
    op.drop_index(
        "ix_outbound_messages_status_due", table_name="outbound_messages", schema="niroo_api"
    )
    op.drop_index(
        op.f("ix_outbound_messages_hire_id"), table_name="outbound_messages", schema="niroo_api"
    )
    op.drop_index(
        op.f("ix_outbound_messages_candidate_id"),
        table_name="outbound_messages",
        schema="niroo_api",
    )
    op.drop_table("outbound_messages", schema="niroo_api")
