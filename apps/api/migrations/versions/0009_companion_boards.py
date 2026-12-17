from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "publications",
        sa.Column(
            "board_links",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        schema="niroo_api",
    )
    op.alter_column("publications", "board_links", server_default=None, schema="niroo_api")
    op.add_column(
        "publications",
        sa.Column("companion_task", sa.String(length=40), nullable=True),
        schema="niroo_api",
    )
    op.add_column(
        "publications",
        sa.Column("attempts", sa.Integer(), server_default=sa.text("0"), nullable=False),
        schema="niroo_api",
    )
    op.alter_column("publications", "attempts", server_default=None, schema="niroo_api")
    op.add_column(
        "publications",
        sa.Column("synced_at", sa.DateTime(timezone=True), nullable=True),
        schema="niroo_api",
    )


def downgrade() -> None:
    for column in ("synced_at", "attempts", "companion_task", "board_links"):
        op.drop_column("publications", column, schema="niroo_api")
