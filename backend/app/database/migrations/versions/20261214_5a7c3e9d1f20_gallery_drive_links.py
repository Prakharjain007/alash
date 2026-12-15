"""Read-only Google Drive links to originals for the couple (no originals through our servers)."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "5a7c3e9d1f20"
down_revision = "4e8d2a91c6f0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "gallery_drive_links",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("studio_id", sa.Uuid(), sa.ForeignKey("studios.id", ondelete="CASCADE"), nullable=False),
        sa.Column("gallery_id", sa.Uuid(), sa.ForeignKey("galleries.id", ondelete="CASCADE"), nullable=False),
        sa.Column(
            "selector_id", sa.Uuid(), sa.ForeignKey("gallery_selectors.id", ondelete="CASCADE"), nullable=True
        ),
        sa.Column("scope", sa.String(length=12), nullable=False),
        sa.Column("photo_id", sa.Uuid(), sa.ForeignKey("photos.id", ondelete="CASCADE"), nullable=True),
        sa.Column("digest", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=12), nullable=False),
        sa.Column("links", postgresql.JSONB(), server_default=sa.text("'[]'"), nullable=False),
        sa.Column("photo_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("skipped", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("error", sa.String(length=300), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_gallery_drive_links_gallery_scope", "gallery_drive_links", ["gallery_id", "scope"])


def downgrade() -> None:
    op.drop_index("ix_gallery_drive_links_gallery_scope", table_name="gallery_drive_links")
    op.drop_table("gallery_drive_links")
