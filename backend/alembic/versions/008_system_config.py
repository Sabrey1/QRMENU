"""Add global system configuration."""

from alembic import op
import sqlalchemy as sa


revision = "008_system_config"
down_revision = "007_tenant_never_expires"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "system_config",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("tenant_id", sa.Integer(), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("show_hide_banner", sa.Boolean(), server_default=sa.text("1"), nullable=False),
        sa.UniqueConstraint("tenant_id", name="uq_system_config_tenant_id"),
    )
    connection = op.get_bind()
    tenants = sa.table("tenants", sa.column("id", sa.Integer()))
    config = sa.table(
        "system_config",
        sa.column("tenant_id", sa.Integer()),
        sa.column("show_hide_banner", sa.Boolean()),
    )
    tenant_ids = connection.execute(sa.select(tenants.c.id)).scalars().all()
    if tenant_ids:
        op.bulk_insert(config, [
            {"tenant_id": tenant_id, "show_hide_banner": True}
            for tenant_id in tenant_ids
        ])


def downgrade():
    op.drop_table("system_config")
