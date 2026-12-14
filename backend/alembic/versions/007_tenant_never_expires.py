"""Add permanent access flag to tenants."""

from alembic import op
import sqlalchemy as sa

revision = "007_tenant_never_expires"
down_revision = "006_tenant_trial_period"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "tenants",
        sa.Column("never_expires", sa.Boolean(), server_default=sa.text("0"), nullable=False),
    )


def downgrade():
    op.drop_column("tenants", "never_expires")
