"""fewer paid WhatsApp messages: capped selection reminders, enquiry alerts off by default

Revision ID: a1b3c5d7e9f2
Revises: f0c2e4a6b8d9
Create Date: 2026-11-13 14:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a1b3c5d7e9f2"
down_revision: str | None = "f0c2e4a6b8d9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "gallery_selectors",
        sa.Column("reminders_sent", sa.SmallInteger(), server_default=sa.text("0"), nullable=False),
    )
    op.alter_column("studios", "lead_whatsapp_alerts", server_default=sa.text("false"))


def downgrade() -> None:
    op.alter_column("studios", "lead_whatsapp_alerts", server_default=sa.text("true"))
    op.drop_column("gallery_selectors", "reminders_sent")
