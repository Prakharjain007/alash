"""studio WhatsApp number and custom links

Revision ID: f4c6e8a0b2d3
Revises: e3b5d7f9a1c2
Create Date: 2026-11-12 15:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "f4c6e8a0b2d3"
down_revision: str | None = "e3b5d7f9a1c2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("studios", sa.Column("whatsapp", sa.String(length=20), nullable=True))
    op.add_column(
        "studios",
        sa.Column(
            "other_links", postgresql.JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False
        ),
    )


def downgrade() -> None:
    op.drop_column("studios", "other_links")
    op.drop_column("studios", "whatsapp")
