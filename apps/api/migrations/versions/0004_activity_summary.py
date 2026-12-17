from collections.abc import Sequence

from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column("activity_items", "summary_fa", new_column_name="summary", schema="niroo_api")


def downgrade() -> None:
    op.alter_column("activity_items", "summary", new_column_name="summary_fa", schema="niroo_api")
