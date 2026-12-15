"""Record which events an invitation guest is attending and their diet."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "6b2d4f8a1c37"
down_revision = "5a7c3e9d1f20"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "invitation_replies",
        sa.Column("events", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
    )
    op.add_column("invitation_replies", sa.Column("dietary", sa.String(), nullable=False, server_default=""))


def downgrade() -> None:
    op.drop_column("invitation_replies", "dietary")
    op.drop_column("invitation_replies", "events")
