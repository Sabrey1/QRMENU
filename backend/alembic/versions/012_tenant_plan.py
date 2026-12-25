"""Add plan field to tenants."""

from alembic import op
import sqlalchemy as sa

revision = "012_tenant_plan"
down_revision = "011_merge_user_approval_appbar"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "tenants",
        sa.Column("plan", sa.String(length=20), server_default="trial", nullable=False),
    )
    op.execute(
        "UPDATE tenants SET plan = CASE "
        "WHEN never_expires = 1 THEN 'forever' "
        "WHEN paid_until > trial_ends_at THEN 'monthly' "
        "ELSE 'trial' END"
    )


def downgrade():
    op.drop_column("tenants", "plan")
