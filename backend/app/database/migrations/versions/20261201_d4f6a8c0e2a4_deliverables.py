"""deliverables tracker

Revision ID: d4f6a8c0e2a4
Revises: c3e5a7c9e1f3
Create Date: 2026-12-01 17:30:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d4f6a8c0e2a4"
down_revision: str | None = "c3e5a7c9e1f3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "deliverables",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("studio_id", sa.Uuid(), sa.ForeignKey("studios.id", ondelete="CASCADE"), nullable=False),
        sa.Column("order_id", sa.Uuid(), sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column(
            "assignee_membership_id", sa.Uuid(), sa.ForeignKey("memberships.id", ondelete="SET NULL")
        ),
        sa.Column("due_on", sa.Date()),
        sa.Column("link", sa.String(500)),
        sa.Column("internal_note", sa.Text()),
        sa.Column("client_note", sa.Text()),
        sa.Column("client_visible", sa.Boolean(), nullable=False),
        sa.Column("position", sa.SmallInteger(), nullable=False),
        sa.Column("delivered_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_deliverables_studio_id", "deliverables", ["studio_id"])
    op.create_index("ix_deliverables_order_id", "deliverables", ["order_id"])


def downgrade() -> None:
    op.drop_index("ix_deliverables_order_id", "deliverables")
    op.drop_index("ix_deliverables_studio_id", "deliverables")
    op.drop_table("deliverables")
