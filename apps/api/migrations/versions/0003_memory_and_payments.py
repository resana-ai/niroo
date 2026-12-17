from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "memory_items",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("business_id", sa.String(length=40), nullable=False),
        sa.Column("key", sa.String(length=60), nullable=False),
        sa.Column("value", sa.String(length=500), nullable=False),
        sa.Column("external_ref", sa.String(length=64), nullable=True),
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
            name=op.f("fk_memory_items_business_id_businesses"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_memory_items")),
        sa.UniqueConstraint("business_id", "key", name=op.f("uq_memory_items_business_id_key")),
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_memory_items_business_id"),
        "memory_items",
        ["business_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_memory_items_tenant_id"),
        "memory_items",
        ["tenant_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_table(
        "payments",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("business_id", sa.String(length=40), nullable=False),
        sa.Column("item", sa.String(length=20), nullable=False),
        sa.Column("hire_id", sa.String(length=40), nullable=True),
        sa.Column("amount_rial", sa.BigInteger(), nullable=False),
        sa.Column("provider", sa.String(length=20), nullable=False),
        sa.Column("authority", sa.String(length=80), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("ref_id", sa.String(length=80), nullable=True),
        sa.Column("created_by", sa.String(length=64), nullable=False),
        sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True),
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
            name=op.f("fk_payments_business_id_businesses"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_payments")),
        sa.UniqueConstraint("authority", name=op.f("uq_payments_authority")),
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_payments_business_id"),
        "payments",
        ["business_id"],
        unique=False,
        schema="niroo_api",
    )
    op.create_index(
        op.f("ix_payments_tenant_id"), "payments", ["tenant_id"], unique=False, schema="niroo_api"
    )

    for table in ("memory_items", "payments"):
        op.execute(f"ALTER TABLE niroo_api.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE niroo_api.{table} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY tenant_isolation ON niroo_api.{table} USING "
            "(tenant_id = current_setting('app.tenant_id', true) OR current_setting('app.tenant_id', true) = '__system__') WITH CHECK "
            "(tenant_id = current_setting('app.tenant_id', true) OR current_setting('app.tenant_id', true) = '__system__')"
        )


def downgrade() -> None:
    op.drop_index(op.f("ix_payments_tenant_id"), table_name="payments", schema="niroo_api")
    op.drop_index(op.f("ix_payments_business_id"), table_name="payments", schema="niroo_api")
    op.drop_table("payments", schema="niroo_api")
    op.drop_index(op.f("ix_memory_items_tenant_id"), table_name="memory_items", schema="niroo_api")
    op.drop_index(
        op.f("ix_memory_items_business_id"), table_name="memory_items", schema="niroo_api"
    )
    op.drop_table("memory_items", schema="niroo_api")
