"""Persist assistant history per member and access revision."""

import sqlalchemy as sa
from alembic import op

revision = "e84dce510f7a"
down_revision = "b8d0f2a4c6e8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "assistant_exchanges",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "membership_id", sa.Uuid(), sa.ForeignKey("memberships.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("access_updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("answer", sa.Text(), nullable=False),
    )
    op.create_index(
        "ix_assistant_exchanges_membership_access",
        "assistant_exchanges",
        ["membership_id", "access_updated_at", "id"],
    )


def downgrade() -> None:
    op.drop_table("assistant_exchanges")
