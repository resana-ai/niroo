from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "businesses",
        sa.Column("resana_org_id", sa.String(length=64), nullable=True),
        schema="niroo_api",
    )
    op.create_unique_constraint(
        op.f("uq_businesses_resana_org_id"), "businesses", ["resana_org_id"], schema="niroo_api"
    )


def downgrade() -> None:
    op.drop_constraint(
        op.f("uq_businesses_resana_org_id"), "businesses", schema="niroo_api", type_="unique"
    )
    op.drop_column("businesses", "resana_org_id", schema="niroo_api")
