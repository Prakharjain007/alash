"""bookable time slots on the studio page; the slot an enquiry chose

Revision ID: a1c3e5a7b9d1
Revises: f0a2b4c6d8e0
Create Date: 2026-12-01 15:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "a1c3e5a7b9d1"
down_revision: str | None = "f0a2b4c6d8e0"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "studio_profiles",
        sa.Column("slots", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
    )
    op.add_column("leads", sa.Column("slot", sa.String(80)))


def downgrade() -> None:
    op.drop_column("leads", "slot")
    op.drop_column("studio_profiles", "slots")
