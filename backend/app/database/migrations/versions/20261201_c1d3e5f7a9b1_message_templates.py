"""message templates: the studio's own wording for the WhatsApp messages the app drafts

Revision ID: c1d3e5f7a9b1
Revises: b0c2d4e6f8a0
Create Date: 2026-12-01 11:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "c1d3e5f7a9b1"
down_revision: str | None = "b0c2d4e6f8a0"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "studios",
        sa.Column(
            "message_templates",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
    )


def downgrade() -> None:
    op.drop_column("studios", "message_templates")
