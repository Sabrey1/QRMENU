"""Correct tenant trials created with identical start and end times."""

from alembic import op

revision = "006_tenant_trial_period"
down_revision = "005_user_role"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        "UPDATE tenants SET trial_ends_at = DATE_ADD(trial_started_at, INTERVAL 7 DAY) "
        "WHERE trial_ends_at = trial_started_at"
    )


def downgrade():
    # Corrected trials cannot be distinguished from intentionally granted trials.
    pass
