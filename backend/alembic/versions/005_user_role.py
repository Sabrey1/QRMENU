"""Add global user roles."""

from alembic import op
import sqlalchemy as sa

revision = "005_user_role"
down_revision = "004_tenant_display_template"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("users", sa.Column("role", sa.String(20), nullable=False, server_default="user"))


def downgrade():
    op.drop_column("users", "role")
