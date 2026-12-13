"""Where a booking's originals are kept offline: hard disk and folder.

Revision ID: 4e8d2a91c6f0
Revises: 9c3f1a7e2b55
Create Date: 2026-12-13
"""

import sqlalchemy as sa
from alembic import op

revision = "4e8d2a91c6f0"
down_revision = "9c3f1a7e2b55"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("orders", sa.Column("storage_disk", sa.String(120), nullable=True))
    op.add_column("orders", sa.Column("storage_local_path", sa.String(400), nullable=True))


def downgrade() -> None:
    op.drop_column("orders", "storage_local_path")
    op.drop_column("orders", "storage_disk")
