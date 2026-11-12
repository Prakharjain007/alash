"""function dates can be to be decided, or pencilled in (tentative)

Revision ID: a5d7f9b1c3e4
Revises: f4c6e8a0b2d3
Create Date: 2026-11-12 17:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a5d7f9b1c3e4"
down_revision: str | None = "f4c6e8a0b2d3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column("event_functions", "event_date", existing_type=sa.Date(), nullable=True)
    op.add_column(
        "event_functions",
        sa.Column("date_tentative", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("event_functions", "date_tentative")
    op.execute("DELETE FROM event_functions WHERE event_date IS NULL")
    op.alter_column("event_functions", "event_date", existing_type=sa.Date(), nullable=False)
