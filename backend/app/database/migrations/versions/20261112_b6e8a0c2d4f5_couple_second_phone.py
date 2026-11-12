"""the couple's second mobile

Revision ID: b6e8a0c2d4f5
Revises: a5d7f9b1c3e4
Create Date: 2026-11-12 18:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b6e8a0c2d4f5"
down_revision: str | None = "a5d7f9b1c3e4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("orders", sa.Column("couple_phone_2", sa.String(length=20), nullable=True))


def downgrade() -> None:
    op.drop_column("orders", "couple_phone_2")
