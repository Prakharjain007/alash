"""Studio functions-per-day limit and closed or limited dates (Settings, Availability)."""

import sqlalchemy as sa
from alembic import op

revision = "7b1c2d3e4f50"
down_revision = "6a873fb0229c"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("studios", sa.Column("functions_per_day", sa.SmallInteger(), nullable=True))
    op.create_table(
        "day_limits",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("studio_id", sa.Uuid(), sa.ForeignKey("studios.id", ondelete="CASCADE"), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("max_functions", sa.SmallInteger(), nullable=False),
        sa.Column("note", sa.String(200), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("studio_id", "day", name="uq_day_limits_studio_day"),
    )


def downgrade() -> None:
    op.drop_table("day_limits")
    op.drop_column("studios", "functions_per_day")
