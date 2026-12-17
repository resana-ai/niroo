from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "publications",
        sa.Column("external_ref", sa.String(length=64), nullable=True),
        schema="niroo_api",
    )


def downgrade() -> None:
    op.drop_column("publications", "external_ref", schema="niroo_api")
