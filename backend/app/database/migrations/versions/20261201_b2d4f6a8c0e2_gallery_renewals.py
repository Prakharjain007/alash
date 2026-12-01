"""client-paid gallery renewals

Revision ID: b2d4f6a8c0e2
Revises: a1c3e5a7b9d1
Create Date: 2026-12-01 15:40:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b2d4f6a8c0e2"
down_revision: str | None = "a1c3e5a7b9d1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "gallery_renewals",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("studio_id", sa.Uuid(), sa.ForeignKey("studios.id", ondelete="CASCADE"), nullable=False),
        sa.Column("gallery_id", sa.Uuid(), sa.ForeignKey("galleries.id", ondelete="CASCADE"), nullable=False),
        sa.Column("amount_paise", sa.Integer(), nullable=False),
        sa.Column("days", sa.Integer(), nullable=False),
        sa.Column("payer_name", sa.String(120), nullable=False),
        sa.Column("reference", sa.String(120)),
        sa.Column("status", sa.String(12), nullable=False, server_default="requested"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("decided_at", sa.DateTime(timezone=True)),
        sa.Column("decided_by", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("new_expires_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_gallery_renewals_gallery_id", "gallery_renewals", ["gallery_id"])


def downgrade() -> None:
    op.drop_index("ix_gallery_renewals_gallery_id", "gallery_renewals")
    op.drop_table("gallery_renewals")
