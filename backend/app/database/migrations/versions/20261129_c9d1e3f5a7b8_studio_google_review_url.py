"""studio Google review link: an optional review card on galleries

Revision ID: c9d1e3f5a7b8
Revises: b8c0d2e4f6a7
Create Date: 2026-11-29 13:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c9d1e3f5a7b8"
down_revision: str | None = "b8c0d2e4f6a7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("studios", sa.Column("google_review_url", sa.String(length=300), nullable=True))


def downgrade() -> None:
    op.drop_column("studios", "google_review_url")
