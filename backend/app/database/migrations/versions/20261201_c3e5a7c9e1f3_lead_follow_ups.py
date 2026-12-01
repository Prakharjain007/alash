"""follow-up tasks on enquiries

Revision ID: c3e5a7c9e1f3
Revises: b2d4f6a8c0e2
Create Date: 2026-12-01 17:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c3e5a7c9e1f3"
down_revision: str | None = "b2d4f6a8c0e2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "tasks", sa.Column("lead_id", sa.Uuid(), sa.ForeignKey("leads.id", ondelete="CASCADE"), nullable=True)
    )
    op.create_index("ix_tasks_lead_id", "tasks", ["lead_id"])


def downgrade() -> None:
    op.drop_index("ix_tasks_lead_id", "tasks")
    op.drop_column("tasks", "lead_id")
