"""Associate a project with an explicitly selected business member."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0014"
down_revision: str | None = "0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "hire_projects",
        sa.Column(
            "manager_member_id",
            sa.String(40),
            sa.ForeignKey("niroo_api.business_members.id", ondelete="SET NULL"),
            nullable=True,
        ),
        schema="niroo_api",
    )
    op.create_index(
        "ix_hire_projects_manager_member_id",
        "hire_projects",
        ["manager_member_id"],
        schema="niroo_api",
    )


def downgrade() -> None:
    op.drop_column("hire_projects", "manager_member_id", schema="niroo_api")
