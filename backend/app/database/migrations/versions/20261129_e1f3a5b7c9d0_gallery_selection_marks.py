"""gallery selection buttons: which of Selected / Important / Remove the family gets

Revision ID: e1f3a5b7c9d0
Revises: d0e2f4a6b8c9
Create Date: 2026-11-29 20:30:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e1f3a5b7c9d0"
down_revision: str | None = "d0e2f4a6b8c9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "galleries",
        sa.Column("selection_marks", sa.String(length=20), nullable=False, server_default="all"),
    )


def downgrade() -> None:
    op.drop_column("galleries", "selection_marks")
