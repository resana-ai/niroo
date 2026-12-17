"""A page link that can be replaced, and a phone number two applicants give."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0011"
down_revision: str | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "candidates",
        sa.Column("link_version", sa.Integer(), server_default=sa.text("0"), nullable=False),
        schema="niroo_api",
    )
    op.add_column(
        "candidates",
        sa.Column("claimed_phone_hash", sa.String(length=64), nullable=True),
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_candidates_claimed_phone_hash"),
        "candidates",
        ["claimed_phone_hash"],
        schema="niroo_api",
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_candidates_claimed_phone_hash"), table_name="candidates", schema="niroo_api"
    )
    op.drop_column("candidates", "claimed_phone_hash", schema="niroo_api")
    op.drop_column("candidates", "link_version", schema="niroo_api")
