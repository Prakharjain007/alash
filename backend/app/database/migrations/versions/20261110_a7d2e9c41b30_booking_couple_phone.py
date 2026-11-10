"""booking couple phone

Revision ID: a7d2e9c41b30
Revises: f4c3a9d2b1e7
Create Date: 2026-11-10
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a7d2e9c41b30"
down_revision: str | None = "f4c3a9d2b1e7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("orders", sa.Column("couple_phone", sa.String(length=20), nullable=True))


def downgrade() -> None:
    op.drop_column("orders", "couple_phone")
