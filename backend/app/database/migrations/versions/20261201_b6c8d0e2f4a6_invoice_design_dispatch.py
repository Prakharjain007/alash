"""invoice design; dispatch dates on bookings

Revision ID: b6c8d0e2f4a6
Revises: a5b7c9d1e3f5
Create Date: 2026-12-01 11:40:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "b6c8d0e2f4a6"
down_revision: str | None = "a5b7c9d1e3f5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("studios", sa.Column("invoice_layout", postgresql.JSONB(), nullable=True))
    op.add_column("orders", sa.Column("dispatch_on", sa.Date()))
    op.add_column("orders", sa.Column("deliver_by", sa.Date()))
    op.add_column("orders", sa.Column("dispatch_note", sa.String(200)))


def downgrade() -> None:
    op.drop_column("orders", "dispatch_note")
    op.drop_column("orders", "deliver_by")
    op.drop_column("orders", "dispatch_on")
    op.drop_column("studios", "invoice_layout")
