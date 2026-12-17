"""Keep expiring Plus time separate from durable single-project purchases."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0016"
down_revision: str | None = "0015"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "candidates",
        sa.Column("assessment_reserved_until", sa.DateTime(timezone=True), nullable=True),
        schema="niroo_api",
    )
    op.add_column(
        "businesses",
        sa.Column("plus_until", sa.DateTime(timezone=True), nullable=True),
        schema="niroo_api",
    )
    op.execute("SET LOCAL app.tenant_id = '__system__'")
    op.execute("""
        UPDATE niroo_api.businesses AS b
        SET plus_until = (
              SELECT max(c.expires_at)
              FROM niroo_api.project_credits c
              WHERE c.business_id = b.id AND c.kind = 'plus' AND c.status = 'active'
            ),
            plan = CASE WHEN EXISTS (
              SELECT FROM niroo_api.project_credits c
              WHERE c.business_id = b.id AND c.kind = 'purchase'
            ) THEN 'project' ELSE 'free' END
        WHERE b.plan = 'plus'
    """)


def downgrade() -> None:
    op.drop_column("candidates", "assessment_reserved_until", schema="niroo_api")
    op.execute("SET LOCAL app.tenant_id = '__system__'")
    op.execute("UPDATE niroo_api.businesses SET plan = 'plus' WHERE plus_until > now()")
    op.drop_column("businesses", "plus_until", schema="niroo_api")
