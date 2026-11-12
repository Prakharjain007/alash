"""studio setting: send new enquiries to the studio's WhatsApp

Revision ID: f0c2e4a6b8d1
Revises: e9b1d3f5a7c8
Create Date: 2026-11-13 10:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f0c2e4a6b8d1"
down_revision: str | None = "e9b1d3f5a7c8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "studios",
        sa.Column("lead_whatsapp_alerts", sa.Boolean(), server_default=sa.text("true"), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("studios", "lead_whatsapp_alerts")
