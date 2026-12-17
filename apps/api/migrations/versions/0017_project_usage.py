"""Track project-level usage without retaining addresses or transcripts."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0017"
down_revision: str | None = "0016"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "project_usage",
        sa.Column("id", sa.String(40), primary_key=True),
        sa.Column("tenant_id", sa.String(40), nullable=False),
        sa.Column(
            "hire_id",
            sa.String(40),
            sa.ForeignKey("niroo_api.hire_projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("meter", sa.String(20), nullable=False),
        sa.Column("request_key", sa.String(64), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("held_until", sa.DateTime(timezone=True), nullable=False),
        sa.Column("settled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reported_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("report_quantity", sa.Integer(), nullable=False),
        sa.UniqueConstraint("hire_id", "meter", "request_key"),
        schema="niroo_api",
    )
    op.create_index(
        "ix_project_usage_tenant_id", "project_usage", ["tenant_id"], schema="niroo_api"
    )
    op.create_index(
        "ix_project_usage_ready", "project_usage", ["reported_at", "settled_at"], schema="niroo_api"
    )
    op.execute("ALTER TABLE niroo_api.project_usage ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE niroo_api.project_usage FORCE ROW LEVEL SECURITY")
    rule = "tenant_id = current_setting('app.tenant_id', true) OR current_setting('app.tenant_id', true) = '__system__'"
    op.execute(
        f"CREATE POLICY tenant_isolation ON niroo_api.project_usage USING ({rule}) WITH CHECK ({rule})"
    )
    op.execute("SET LOCAL app.tenant_id = '__system__'")
    op.execute("""
       INSERT INTO niroo_api.project_usage
         (id, tenant_id, hire_id, meter, request_key, quantity, held_until, settled_at, reported_at, report_quantity)
       SELECT m.id, m.tenant_id, m.hire_id, 'sms', encode(sha256(convert_to(m.id, 'UTF8')), 'hex'),
              1, m.sent_at, m.sent_at, m.sent_at, 0
       FROM niroo_api.outbound_messages m
       JOIN niroo_api.hire_projects h ON h.id=m.hire_id AND h.tenant_id=m.tenant_id
       WHERE m.channel='sms' AND m.status='sent' AND m.sent_at IS NOT NULL AND m.recipient='candidate'
    """)


def downgrade() -> None:
    op.drop_table("project_usage", schema="niroo_api")
