"""Add invitation websites and guest replies."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "4d920ca53a19"
down_revision = "3f429a2c9910"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "invitation_sites",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("studio_id", sa.Uuid(), sa.ForeignKey("studios.id", ondelete="CASCADE"), nullable=False),
        sa.Column("design", postgresql.JSONB(), nullable=False),
    )
    op.create_index("ix_invitation_sites_studio_id", "invitation_sites", ["studio_id"])
    op.create_table(
        "invitation_replies",
        sa.Column(
            "site_id", sa.Uuid(), sa.ForeignKey("invitation_sites.id", ondelete="CASCADE"), primary_key=True
        ),
        sa.Column("guest_id", sa.Uuid(), primary_key=True),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("attendance", sa.String(), nullable=False),
        sa.Column("party", sa.Integer(), nullable=False),
        sa.Column("note", sa.String(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("invitation_replies")
    op.drop_table("invitation_sites")
