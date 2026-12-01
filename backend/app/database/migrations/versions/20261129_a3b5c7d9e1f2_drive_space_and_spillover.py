"""drive space: Google storage figures and "full" per account; studio spill-over switch

Revision ID: a3b5c7d9e1f2
Revises: f2a4b6c8d0e1
Create Date: 2026-11-29 23:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a3b5c7d9e1f2"
down_revision: str | None = "f2a4b6c8d0e1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("drive_connections", sa.Column("quota_limit", sa.BigInteger(), nullable=True))
    op.add_column("drive_connections", sa.Column("quota_used", sa.BigInteger(), nullable=True))
    op.add_column("drive_connections", sa.Column("quota_checked_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("drive_connections", sa.Column("full_since", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "studios", sa.Column("drive_spillover", sa.Boolean(), nullable=False, server_default=sa.text("true"))
    )


def downgrade() -> None:
    op.drop_column("studios", "drive_spillover")
    op.drop_column("drive_connections", "full_since")
    op.drop_column("drive_connections", "quota_checked_at")
    op.drop_column("drive_connections", "quota_used")
    op.drop_column("drive_connections", "quota_limit")
