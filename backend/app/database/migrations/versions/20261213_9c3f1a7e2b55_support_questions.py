"""Help & FAQ questions studios send to the Studio Slate team.

Revision ID: 9c3f1a7e2b55
Revises: 7b1e5c2d8a40
Create Date: 2026-12-13
"""

import sqlalchemy as sa
from alembic import op

revision = "9c3f1a7e2b55"
down_revision = "7b1e5c2d8a40"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "support_questions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("studio_id", sa.Uuid(), sa.ForeignKey("studios.id", ondelete="CASCADE"), nullable=False),
        sa.Column("asked_by", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("topic", sa.String(40), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("page", sa.String(200), nullable=True),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("answer", sa.Text(), nullable=True),
        sa.Column("answered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("answered_by", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_support_questions_studio_created", "support_questions", ["studio_id", "created_at"])
    op.create_index("ix_support_questions_status_created", "support_questions", ["status", "created_at"])


def downgrade() -> None:
    op.drop_table("support_questions")
