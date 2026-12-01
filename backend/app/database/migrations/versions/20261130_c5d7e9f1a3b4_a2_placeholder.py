"""agent 2 - bookings and clients: booking numbers, couple names, venue map links, crew fee and
brief per assignment, client source / company / GSTIN and the manual "Lost" status

Revision ID: c5d7e9f1a3b4
Revises: b4c6d8e0f2a3
Create Date: 2026-11-30 09:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c5d7e9f1a3b4"
down_revision: str | None = "b4c6d8e0f2a3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Booking numbers: a studio prefix and running counter; every booking gets "BK-0042".
    op.add_column(
        "studios",
        sa.Column("booking_prefix", sa.String(length=12), nullable=False, server_default="BK-"),
    )
    op.add_column(
        "studios",
        sa.Column("booking_next_number", sa.Integer(), nullable=False, server_default="1"),
    )
    op.add_column("orders", sa.Column("number", sa.String(length=24), nullable=True))
    # Existing bookings are numbered in creation order within each studio.
    op.execute(
        """
        UPDATE orders o SET number = 'BK-' || lpad(n.rn::text, 4, '0')
        FROM (
            SELECT id, row_number() OVER (PARTITION BY studio_id ORDER BY created_at, id) AS rn
            FROM orders
        ) n
        WHERE o.id = n.id
        """
    )
    op.execute(
        """
        UPDATE studios s SET booking_next_number = c.n + 1
        FROM (SELECT studio_id, count(*) AS n FROM orders GROUP BY studio_id) c
        WHERE s.id = c.studio_id
        """
    )
    op.alter_column("orders", "number", nullable=False)
    op.create_unique_constraint("uq_orders_studio_id_number", "orders", ["studio_id", "number"])
    op.create_check_constraint(
        "ck_studios_booking_next_number_positive", "studios", "booking_next_number >= 1"
    )

    op.add_column("orders", sa.Column("bride_name", sa.String(length=80), nullable=True))
    op.add_column("orders", sa.Column("groom_name", sa.String(length=80), nullable=True))

    op.add_column("event_functions", sa.Column("map_url", sa.String(length=500), nullable=True))

    op.add_column("function_crew", sa.Column("fee_paise", sa.BigInteger(), nullable=True))
    op.add_column("function_crew", sa.Column("brief", sa.String(length=300), nullable=True))
    op.create_check_constraint(
        "ck_function_crew_fee_non_negative", "function_crew", "fee_paise IS NULL OR fee_paise >= 0"
    )
    # Existing assignments take the crew member's daily rate as their fee.
    op.execute(
        """
        UPDATE function_crew fc SET fee_paise = cm.daily_rate_paise
        FROM crew_members cm WHERE cm.id = fc.crew_member_id
        """
    )

    op.add_column("clients", sa.Column("source", sa.String(length=40), nullable=True))
    op.add_column("clients", sa.Column("company", sa.String(length=120), nullable=True))
    op.add_column("clients", sa.Column("gstin", sa.String(length=20), nullable=True))
    op.add_column("clients", sa.Column("lost_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("clients", sa.Column("lost_reason", sa.String(length=200), nullable=True))


def downgrade() -> None:
    for column in ("lost_reason", "lost_at", "gstin", "company", "source"):
        op.drop_column("clients", column)
    op.drop_constraint("ck_function_crew_fee_non_negative", "function_crew", type_="check")
    op.drop_column("function_crew", "brief")
    op.drop_column("function_crew", "fee_paise")
    op.drop_column("event_functions", "map_url")
    op.drop_column("orders", "groom_name")
    op.drop_column("orders", "bride_name")
    op.drop_constraint("uq_orders_studio_id_number", "orders", type_="unique")
    op.drop_column("orders", "number")
    op.drop_constraint("ck_studios_booking_next_number_positive", "studios", type_="check")
    op.drop_column("studios", "booking_next_number")
    op.drop_column("studios", "booking_prefix")
