"""Persist assistant settings and a bounded reply recovery reference."""

import sqlalchemy as sa
from alembic import op

revision = "e27fe0f5bce7"
down_revision = "75e89ce13ab0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "assistant_preferences",
        sa.Column(
            "membership_id", sa.Uuid(), sa.ForeignKey("memberships.id", ondelete="CASCADE"), primary_key=True
        ),
        sa.Column("reply_language", sa.String(12), nullable=False),
        sa.Column("speech_language", sa.String(12), nullable=False),
        sa.Column("studio_check_in", sa.Boolean(), nullable=False),
    )
    op.add_column("assistant_exchanges", sa.Column("request_id", sa.Uuid(), nullable=True))
    op.create_index(
        "ix_assistant_exchanges_member_request",
        "assistant_exchanges",
        ["membership_id", "request_id"],
        unique=True,
        postgresql_where=sa.text("request_id IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("ix_assistant_exchanges_member_request", table_name="assistant_exchanges")
    op.drop_column("assistant_exchanges", "request_id")
    op.drop_table("assistant_preferences")
