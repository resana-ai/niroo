from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TENANT_RULE = (
    "tenant_id = current_setting('app.tenant_id', true) "
    "OR current_setting('app.tenant_id', true) = '__system__'"
)


def upgrade() -> None:
    op.add_column(
        "businesses",
        sa.Column("pool_enabled", sa.Boolean(), server_default=sa.false(), nullable=False),
        schema="niroo_api",
    )
    op.alter_column("businesses", "pool_enabled", server_default=None, schema="niroo_api")
    op.add_column(
        "hire_projects",
        sa.Column("always_on", sa.Boolean(), server_default=sa.false(), nullable=False),
        schema="niroo_api",
    )
    op.alter_column("hire_projects", "always_on", server_default=None, schema="niroo_api")
    op.create_table(
        "pool_entries",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("business_id", sa.String(length=40), nullable=False),
        sa.Column("candidate_id", sa.String(length=40), nullable=False),
        sa.Column("source_hire_id", sa.String(length=40), nullable=False),
        sa.Column("role_title", sa.String(length=120), nullable=False),
        sa.Column("city", sa.String(length=60), nullable=True),
        sa.Column("band", sa.String(length=20), nullable=True),
        sa.Column("consent_ref", sa.String(length=64), nullable=False),
        sa.Column("joined_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_invited_hire_id", sa.String(length=40), nullable=True),
        sa.Column("last_invited_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("tenant_id", sa.String(length=40), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["business_id"],
            ["niroo_api.businesses.id"],
            name=op.f("fk_pool_entries_business_id_businesses"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["candidate_id"],
            ["niroo_api.candidates.id"],
            name=op.f("fk_pool_entries_candidate_id_candidates"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_pool_entries")),
        sa.UniqueConstraint(
            "business_id", "candidate_id", name=op.f("uq_pool_entries_business_id_candidate_id")
        ),
        schema="niroo_api",
    )
    for column in ("business_id", "candidate_id", "expires_at", "tenant_id"):
        op.create_index(
            op.f(f"ix_pool_entries_{column}"),
            "pool_entries",
            [column],
            unique=False,
            schema="niroo_api",
        )
    op.execute("ALTER TABLE niroo_api.pool_entries ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE niroo_api.pool_entries FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY tenant_isolation ON niroo_api.pool_entries "
        f"USING ({TENANT_RULE}) WITH CHECK ({TENANT_RULE})"
    )


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS tenant_isolation ON niroo_api.pool_entries")
    op.drop_table("pool_entries", schema="niroo_api")
    op.drop_column("hire_projects", "always_on", schema="niroo_api")
    op.drop_column("businesses", "pool_enabled", schema="niroo_api")
