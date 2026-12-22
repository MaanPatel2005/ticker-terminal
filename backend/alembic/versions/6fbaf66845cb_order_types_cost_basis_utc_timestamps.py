"""order types, cost basis, utc timestamps

Revision ID: 6fbaf66845cb
Revises: 488bd1745dc1
Create Date: 2026-12-21 23:19:21.166335

"""
from typing import Sequence, Union

from alembic import op
from decimal import Decimal

import sqlalchemy as sa

import app.db.types


# revision identifiers, used by Alembic.
revision: str = '6fbaf66845cb'
down_revision: Union[str, Sequence[str], None] = '488bd1745dc1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add limit/stop/time-in-force order fields; store each position's total cost."""
    with op.batch_alter_table("orders", schema=None) as batch_op:
        batch_op.add_column(sa.Column("limit_price", app.db.types.Money(length=40), nullable=True))
        batch_op.add_column(sa.Column("stop_price", app.db.types.Money(length=40), nullable=True))
        batch_op.add_column(
            sa.Column("time_in_force", sa.String(length=4), nullable=False, server_default="day")
        )
        batch_op.add_column(sa.Column("expires_at", app.db.types.UTCDateTime(), nullable=True))
        batch_op.add_column(sa.Column("triggered_at", app.db.types.UTCDateTime(), nullable=True))

    # cost_basis replaces the rounded avg_cost: fill it from avg_cost x quantity first.
    with op.batch_alter_table("position", schema=None) as batch_op:
        batch_op.add_column(sa.Column("cost_basis", app.db.types.Money(length=40), nullable=True))
    conn = op.get_bind()
    for row_id, quantity, avg_cost in conn.execute(
        sa.text("SELECT id, quantity, avg_cost FROM position")
    ).all():
        basis = (Decimal(str(avg_cost)) * abs(quantity)).quantize(Decimal("0.0001"))
        conn.execute(
            sa.text("UPDATE position SET cost_basis = :basis WHERE id = :id"),
            {"basis": str(basis), "id": row_id},
        )
    with op.batch_alter_table("position", schema=None) as batch_op:
        batch_op.alter_column("cost_basis", existing_type=app.db.types.Money(length=40), nullable=False)
        batch_op.drop_column("avg_cost")


def downgrade() -> None:
    # Phase 4a only understands market buys and sells. Rolling back with limit or
    # stop orders would turn them into market orders, and it cannot represent
    # short positions, so refuse instead of silently changing what users asked for.
    conn = op.get_bind()
    unsafe_orders = conn.execute(
        sa.text(
            "SELECT COUNT(*) FROM orders "
            "WHERE type IN ('limit', 'stop') OR side IN ('short', 'cover')"
        )
    ).scalar()
    shorts = conn.execute(sa.text("SELECT COUNT(*) FROM position WHERE quantity < 0")).scalar()
    if unsafe_orders or shorts:
        raise RuntimeError(
            "Cannot downgrade below Phase 4b: the database has limit/stop orders, short or "
            "cover orders, or short positions that Phase 4a cannot handle safely. Cancel "
            "them and close shorts (or reset the paper account) first."
        )

    with op.batch_alter_table("position", schema=None) as batch_op:
        batch_op.add_column(sa.Column("avg_cost", sa.VARCHAR(length=40), nullable=True))
    conn = op.get_bind()
    for row_id, quantity, basis in conn.execute(
        sa.text("SELECT id, quantity, cost_basis FROM position")
    ).all():
        avg = (Decimal(str(basis)) / abs(quantity)).quantize(Decimal("0.0001")) if quantity else 0
        conn.execute(
            sa.text("UPDATE position SET avg_cost = :avg WHERE id = :id"),
            {"avg": str(avg), "id": row_id},
        )
    with op.batch_alter_table("position", schema=None) as batch_op:
        batch_op.alter_column("avg_cost", existing_type=sa.VARCHAR(length=40), nullable=False)
        batch_op.drop_column("cost_basis")

    with op.batch_alter_table("orders", schema=None) as batch_op:
        batch_op.drop_column("triggered_at")
        batch_op.drop_column("expires_at")
        batch_op.drop_column("time_in_force")
        batch_op.drop_column("stop_price")
        batch_op.drop_column("limit_price")
