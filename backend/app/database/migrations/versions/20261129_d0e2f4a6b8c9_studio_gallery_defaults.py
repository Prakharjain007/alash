"""studio gallery defaults: settings copied into each new gallery

Revision ID: d0e2f4a6b8c9
Revises: c9d1e3f5a7b8
Create Date: 2026-11-29 18:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "d0e2f4a6b8c9"
down_revision: str | None = "c9d1e3f5a7b8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "studios",
        sa.Column(
            "gallery_defaults",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
    )


def downgrade() -> None:
    op.drop_column("studios", "gallery_defaults")
