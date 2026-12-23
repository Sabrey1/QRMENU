"""Add public menu app bar visibility setting."""

from alembic import op
import sqlalchemy as sa


revision = "010_system_config_appbar"
down_revision = "009_menu_item_currency"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "system_config",
        sa.Column("show_hide_appbar", sa.Boolean(), server_default=sa.text("1"), nullable=False),
    )


def downgrade():
    op.drop_column("system_config", "show_hide_appbar")
