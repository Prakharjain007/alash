"""Guest page looks: the studio's own and each event's (owner request 2026-12-08)."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "a7c9e1b3d5f7"
down_revision = "f1a2b3c4d5e6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "guest_brands",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("studio_id", sa.Uuid(), nullable=False),
        sa.Column("gallery_id", sa.Uuid(), nullable=True),
        sa.Column(
            "look",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("cover_key", sa.String(length=300), nullable=True),
        sa.Column("logo_key", sa.String(length=300), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["gallery_id"], ["galleries.id"], name="fk_guest_brands_gallery_id_galleries", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["studio_id"], ["studios.id"], name="fk_guest_brands_studio_id_studios", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_guest_brands"),
        sa.UniqueConstraint("gallery_id", name="uq_guest_brands_gallery_id"),
    )
    op.create_index(
        "uq_guest_brands_studio_default",
        "guest_brands",
        ["studio_id"],
        unique=True,
        postgresql_where=sa.text("gallery_id IS NULL"),
    )


def downgrade() -> None:
    op.drop_index("uq_guest_brands_studio_default", table_name="guest_brands")
    op.drop_table("guest_brands")
