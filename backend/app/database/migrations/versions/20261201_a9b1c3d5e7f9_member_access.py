"""team access: a member's own access list (capabilities) on top of the new sales, accountant and
viewer roles

Revision ID: a9b1c3d5e7f9
Revises: f8a0b2c4d6e7
Create Date: 2026-12-01 09:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "a9b1c3d5e7f9"
down_revision: str | None = "f8a0b2c4d6e7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "memberships", sa.Column("capabilities", postgresql.JSONB(astext_type=sa.Text()), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("memberships", "capabilities")
