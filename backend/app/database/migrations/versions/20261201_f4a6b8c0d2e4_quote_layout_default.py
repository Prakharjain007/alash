"""studio default quotation design

Revision ID: f4a6b8c0d2e4
Revises: e3f5a7b9c1d3
Create Date: 2026-12-01 10:40:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "f4a6b8c0d2e4"
down_revision: str | None = "e3f5a7b9c1d3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("studios", sa.Column("quote_layout_default", postgresql.JSONB(), nullable=True))


def downgrade() -> None:
    op.drop_column("studios", "quote_layout_default")
