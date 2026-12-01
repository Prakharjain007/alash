"""studio's own WhatsApp Business number

Revision ID: f0a2b4c6d8e0
Revises: e9f1a3b5c7d9
Create Date: 2026-12-01 13:30:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "f0a2b4c6d8e0"
down_revision: str | None = "e9f1a3b5c7d9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("studios", sa.Column("whatsapp_sender", postgresql.JSONB(), nullable=True))


def downgrade() -> None:
    op.drop_column("studios", "whatsapp_sender")
