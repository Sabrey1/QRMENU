"""Add developer approval state to user accounts."""

from alembic import op
import sqlalchemy as sa


revision = "010_user_approval"
down_revision = "009_menu_item_currency"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "users",
        sa.Column("is_approved", sa.Boolean(), server_default=sa.text("1"), nullable=False),
    )


def downgrade():
    op.drop_column("users", "is_approved")
