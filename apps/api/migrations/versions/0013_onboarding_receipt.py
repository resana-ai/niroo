"""Record a successful onboarding transfer once per hiring decision."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0013"
down_revision: str | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "decisions",
        sa.Column("onboarding_shared_at", sa.DateTime(timezone=True), nullable=True),
        schema="niroo_api",
    )


def downgrade() -> None:
    op.drop_column("decisions", "onboarding_shared_at", schema="niroo_api")
