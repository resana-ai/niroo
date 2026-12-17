"""The mark of an outbox row that was set aside (docs/runbooks/consumer-lag.md)."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0012"
down_revision: str | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("outbox", sa.Column("refused", sa.String(20), nullable=True), schema="niroo_api")
    op.create_index(
        "ix_outbox_refused",
        "outbox",
        ["refused"],
        schema="niroo_api",
        postgresql_where=sa.text("refused IS NOT NULL"),
    )


def downgrade() -> None:
    # the version before puts everything it does not know on the bus; events that came from there
    # are closed and kept
    op.execute(
        "UPDATE niroo_api.outbox SET published_at = now() "
        "WHERE topic = 'incoming' AND published_at IS NULL"
    )
    op.drop_index("ix_outbox_refused", table_name="outbox", schema="niroo_api")
    op.drop_column("outbox", "refused", schema="niroo_api")
