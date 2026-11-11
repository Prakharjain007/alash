"""remove the public portfolio and the referral programme

Revision ID: e3b5d7f9a1c2
Revises: d2a4c6e8f0b1
Create Date: 2026-11-12 13:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "e3b5d7f9a1c2"
down_revision: str | None = "d2a4c6e8f0b1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_column("galleries", "featured")
    op.drop_column("studios", "referred_by_studio_id")
    op.drop_column("studios", "referral_code")
    op.drop_column("studios", "portfolio_bio")
    op.drop_column("studios", "portfolio_enabled")
    op.drop_column("studios", "slug")


def downgrade() -> None:
    op.add_column("studios", sa.Column("slug", sa.String(length=60), nullable=True, unique=True))
    op.add_column(
        "studios",
        sa.Column("portfolio_enabled", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )
    op.add_column("studios", sa.Column("portfolio_bio", sa.String(length=1000), nullable=True))
    op.add_column("studios", sa.Column("referral_code", sa.String(length=12), nullable=True, unique=True))
    op.add_column(
        "studios",
        sa.Column(
            "referred_by_studio_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("studios.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column(
        "galleries", sa.Column("featured", sa.Boolean(), server_default=sa.text("false"), nullable=False)
    )
