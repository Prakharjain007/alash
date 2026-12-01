"""private favourites in client galleries; gallery closing warnings

Revision ID: d8e0f2a4b6c8
Revises: c7d9e1f3a5b7
Create Date: 2026-12-01 12:40:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d8e0f2a4b6c8"
down_revision: str | None = "c7d9e1f3a5b7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "gallery_favourites",
        sa.Column(
            "selector_id",
            sa.Uuid(),
            sa.ForeignKey("gallery_selectors.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("photo_id", sa.Uuid(), sa.ForeignKey("photos.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.add_column("galleries", sa.Column("expiry_warned", sa.Integer()))


def downgrade() -> None:
    op.drop_column("galleries", "expiry_warned")
    op.drop_table("gallery_favourites")
