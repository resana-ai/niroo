"""Effective-dated staffing and owner-reviewed payroll proposals."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0015"
down_revision: str | None = "0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "staffing_plans",
        sa.Column("id", sa.String(40), primary_key=True),
        sa.Column("tenant_id", sa.String(40), nullable=False),
        sa.Column(
            "hire_id",
            sa.String(40),
            sa.ForeignKey("niroo_api.hire_projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("role_title", sa.String(120), nullable=False),
        sa.Column("branch", sa.String(100), nullable=False),
        sa.Column("shift", sa.String(20), nullable=False),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("seats", sa.Integer(), nullable=False),
        sa.Column("salary_rial", sa.BigInteger(), nullable=False),
        sa.Column("benefits_rial", sa.BigInteger(), nullable=False),
        sa.Column("assumptions", sa.String(600), nullable=False),
        sa.Column("requested_by", sa.String(40), nullable=False),
        sa.Column("requester_name", sa.String(120), nullable=False),
        sa.Column("approver_id", sa.String(40), nullable=False),
        sa.Column("approver_name", sa.String(120), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True)),
        sa.Column("decision_note", sa.String(400)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        schema="niroo_api",
    )
    op.create_index(
        "ix_staffing_plans_tenant_id", "staffing_plans", ["tenant_id"], schema="niroo_api"
    )
    op.create_index(
        "uq_staffing_plans_pending",
        "staffing_plans",
        ["hire_id"],
        unique=True,
        postgresql_where=sa.text("status = 'pending'"),
        schema="niroo_api",
    )
    op.create_index(
        "ix_staffing_plans_coverage",
        "staffing_plans",
        ["tenant_id", "status", "hire_id", "effective_from"],
        schema="niroo_api",
    )
    op.execute("ALTER TABLE niroo_api.staffing_plans ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE niroo_api.staffing_plans FORCE ROW LEVEL SECURITY")
    rule = "tenant_id = current_setting('app.tenant_id', true) OR current_setting('app.tenant_id', true) = '__system__'"
    op.execute(
        f"CREATE POLICY tenant_isolation ON niroo_api.staffing_plans USING ({rule}) WITH CHECK ({rule})"
    )


def downgrade() -> None:
    op.drop_table("staffing_plans", schema="niroo_api")
