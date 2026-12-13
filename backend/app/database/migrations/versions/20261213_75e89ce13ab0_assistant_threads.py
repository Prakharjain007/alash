"""Add named conversations while preserving the existing general chat."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "75e89ce13ab0"
down_revision = "4e8d2a91c6f0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "assistant_threads",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "membership_id", sa.Uuid(), sa.ForeignKey("memberships.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("access_updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("title", sa.String(100), nullable=False),
        sa.Column("pinned", sa.Boolean(), nullable=False),
        sa.Column("archived", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index(
        "ix_assistant_threads_member_revision", "assistant_threads", ["membership_id", "access_updated_at"]
    )
    op.add_column("assistant_exchanges", sa.Column("thread_id", sa.Uuid(), nullable=True))
    op.add_column("assistant_exchanges", sa.Column("feedback", sa.String(12), nullable=True))
    op.add_column("assistant_exchanges", sa.Column("links", postgresql.JSONB(), nullable=True))
    op.add_column("assistant_exchanges", sa.Column("route", sa.String(12), nullable=True))
    op.create_foreign_key(
        "fk_assistant_exchanges_thread_id_assistant_threads",
        "assistant_exchanges",
        "assistant_threads",
        ["thread_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index("ix_assistant_exchanges_thread_id", "assistant_exchanges", ["thread_id"])


def downgrade() -> None:
    op.drop_column("assistant_exchanges", "feedback")
    op.drop_column("assistant_exchanges", "links")
    op.drop_column("assistant_exchanges", "route")
    op.drop_index("ix_assistant_exchanges_thread_id", table_name="assistant_exchanges")
    op.drop_constraint(
        "fk_assistant_exchanges_thread_id_assistant_threads", "assistant_exchanges", type_="foreignkey"
    )
    op.drop_column("assistant_exchanges", "thread_id")
    op.drop_table("assistant_threads")
