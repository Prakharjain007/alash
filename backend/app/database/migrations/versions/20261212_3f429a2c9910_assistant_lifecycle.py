"""Store assistant review state and enable bounded transcript retention."""

import sqlalchemy as sa
from alembic import op

revision = "3f429a2c9910"
down_revision = "d2f4b6a8c0e1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "assistant_exchanges",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.execute(
        "UPDATE assistant_exchanges SET created_at = "
        "to_timestamp(('x' || substr(replace(id::text, '-', ''), 1, 12))::bit(48)::bigint / 1000.0)"
    )
    op.create_index("ix_assistant_exchanges_created_at", "assistant_exchanges", ["created_at"])
    op.create_table(
        "assistant_actions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "exchange_id",
            sa.Uuid(),
            sa.ForeignKey("assistant_exchanges.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("review", sa.Text()),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("terminal", sa.Text()),
    )
    op.create_index("ix_assistant_actions_exchange_id", "assistant_actions", ["exchange_id"])


def downgrade() -> None:
    op.drop_table("assistant_actions")
    op.drop_index("ix_assistant_exchanges_created_at", table_name="assistant_exchanges")
    op.drop_column("assistant_exchanges", "created_at")
