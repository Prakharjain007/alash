"""agent 4 - guest gallery growth: Instagram step, guest details form, download quality per gallery

Revision ID: e7f9a1b3c5d6
Revises: d6e8f0a2b4c5
Create Date: 2026-11-30 09:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "e7f9a1b3c5d6"
down_revision: str | None = "d6e8f0a2b4c5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "galleries", sa.Column("instagram_step", sa.Boolean(), nullable=False, server_default=sa.false())
    )
    op.add_column(
        "galleries",
        sa.Column(
            "guest_details",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
    )
    op.add_column(
        "galleries",
        sa.Column("guest_download_size", sa.String(length=8), nullable=False, server_default="web"),
    )
    op.add_column(
        "galleries",
        sa.Column("client_download_size", sa.String(length=8), nullable=False, server_default="original"),
    )
    op.add_column("guests", sa.Column("contact_phone", sa.String(length=20), nullable=True))
    op.add_column("guests", sa.Column("may_contact", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("guests", sa.Column("details_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("guests", "details_at")
    op.drop_column("guests", "may_contact")
    op.drop_column("guests", "contact_phone")
    op.drop_column("galleries", "client_download_size")
    op.drop_column("galleries", "guest_download_size")
    op.drop_column("galleries", "guest_details")
    op.drop_column("galleries", "instagram_step")
