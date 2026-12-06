"""Add studio booking reminders and booking-level delivery tracking."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "6a873fb0229c"
down_revision = "ac18e6c542f1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "studios",
        sa.Column("booking_reminders", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
    )
    op.add_column("orders", sa.Column("booking_details_reminded_on", sa.Date(), nullable=True))


def downgrade() -> None:
    op.drop_column("orders", "booking_details_reminded_on")
    op.drop_column("studios", "booking_reminders")
