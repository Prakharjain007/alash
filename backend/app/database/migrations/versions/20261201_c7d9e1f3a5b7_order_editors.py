"""editors given one booking's photos and gallery

Revision ID: c7d9e1f3a5b7
Revises: b6c8d0e2f4a6
Create Date: 2026-12-01 12:10:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c7d9e1f3a5b7"
down_revision: str | None = "b6c8d0e2f4a6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "order_editors",
        sa.Column("order_id", sa.Uuid(), sa.ForeignKey("orders.id", ondelete="CASCADE"), primary_key=True),
        sa.Column(
            "membership_id", sa.Uuid(), sa.ForeignKey("memberships.id", ondelete="CASCADE"), primary_key=True
        ),
        sa.Column("studio_id", sa.Uuid(), sa.ForeignKey("studios.id", ondelete="CASCADE"), nullable=False),
    )
    op.create_index("ix_order_editors_membership_id", "order_editors", ["membership_id"])


def downgrade() -> None:
    op.drop_index("ix_order_editors_membership_id", "order_editors")
    op.drop_table("order_editors")
