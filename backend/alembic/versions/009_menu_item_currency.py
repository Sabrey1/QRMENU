"""Add currency code and symbol to menu items."""

from alembic import op
import sqlalchemy as sa


revision = "009_menu_item_currency"
down_revision = "008_system_config"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("menu_items", sa.Column("currency", sa.String(3), nullable=True))
    op.add_column("menu_items", sa.Column("currency_symbol", sa.String(10), nullable=True))

    connection = op.get_bind()
    menu_items = sa.table(
        "menu_items",
        sa.column("id", sa.Integer()),
        sa.column("tenant_id", sa.Integer()),
        sa.column("currency", sa.String(3)),
        sa.column("currency_symbol", sa.String(10)),
    )
    tenants = sa.table(
        "tenants",
        sa.column("id", sa.Integer()),
        sa.column("currency_code", sa.String(3)),
    )
    rows = connection.execute(
        sa.select(menu_items.c.id, tenants.c.currency_code).select_from(
            menu_items.join(tenants, menu_items.c.tenant_id == tenants.c.id)
        )
    )
    for item_id, currency in rows:
        symbol = {"KHR": "\u17db", "USD": "$"}.get(currency, currency)
        connection.execute(
            sa.update(menu_items)
            .where(menu_items.c.id == item_id)
            .values(currency=currency, currency_symbol=symbol)
        )

    op.alter_column(
        "menu_items", "currency", existing_type=sa.String(3), nullable=False,
        server_default=sa.text("'KHR'"),
    )
    op.alter_column(
        "menu_items", "currency_symbol", existing_type=sa.String(10), nullable=False,
        server_default=sa.text("'\u17db'"),
    )


def downgrade():
    op.drop_column("menu_items", "currency_symbol")
    op.drop_column("menu_items", "currency")
