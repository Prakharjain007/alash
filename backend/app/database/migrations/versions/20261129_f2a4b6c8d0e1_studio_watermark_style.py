"""studio watermark style: text or logo, position, size, opacity and margin

Revision ID: f2a4b6c8d0e1
Revises: e1f3a5b7c9d0
Create Date: 2026-11-29 21:30:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "f2a4b6c8d0e1"
down_revision: str | None = "e1f3a5b7c9d0"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "studios",
        sa.Column(
            "watermark_style",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
    )


def downgrade() -> None:
    op.drop_column("studios", "watermark_style")
