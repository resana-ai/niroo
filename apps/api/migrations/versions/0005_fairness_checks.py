from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "fairness_checks",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column(
            "run_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("sampled", sa.Integer(), nullable=False),
        sa.Column("perturbations", sa.Integer(), nullable=False),
        sa.Column("flips", sa.Integer(), nullable=False),
        sa.Column("by_attribute", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_fairness_checks")),
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_fairness_checks_run_at"),
        "fairness_checks",
        ["run_at"],
        unique=False,
        schema="niroo_api",
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_fairness_checks_run_at"), table_name="fairness_checks", schema="niroo_api"
    )
    op.drop_table("fairness_checks", schema="niroo_api")
