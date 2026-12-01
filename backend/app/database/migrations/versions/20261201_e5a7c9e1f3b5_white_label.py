"""white label: per-studio switch, allowed per plan

Revision ID: e5a7c9e1f3b5
Revises: d4f6a8c0e2a4
Create Date: 2026-12-01 18:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e5a7c9e1f3b5"
down_revision: str | None = "d4f6a8c0e2a4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("studios", sa.Column("white_label", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("plans", sa.Column("white_label", sa.Boolean(), nullable=False, server_default=sa.true()))


def downgrade() -> None:
    op.drop_column("plans", "white_label")
    op.drop_column("studios", "white_label")
