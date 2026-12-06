"""Shares: view-and-download links for photos picked on the studio's own disk (ADR 0017).

Photos and folders may now belong to a share instead of a booking: order_id becomes nullable and
exactly one of order_id / share_id is set.
"""

import sqlalchemy as sa
from alembic import op

revision = "c3d4e5f6a7b8"
down_revision = "ab91ec7526d0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "shares",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("studio_id", sa.Uuid(), sa.ForeignKey("studios.id", ondelete="CASCADE"), nullable=False),
        sa.Column("order_id", sa.Uuid(), sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=True),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("message", sa.String(500), nullable=True),
        sa.Column("code", sa.String(24), nullable=False),
        sa.Column("pin_hash", sa.Text(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("purged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("code", name="uq_shares_code"),
    )
    op.create_index("ix_shares_studio_id", "shares", ["studio_id"])
    op.create_index("ix_shares_order_id", "shares", ["order_id"])
    for table in ("photo_folders", "photos"):
        op.add_column(
            table,
            sa.Column("share_id", sa.Uuid(), sa.ForeignKey("shares.id", ondelete="CASCADE"), nullable=True),
        )
        op.alter_column(table, "order_id", existing_type=sa.Uuid(), nullable=True)
        op.create_check_constraint(
            op.f(f"ck_{table}_order_or_share"), table, "(order_id IS NULL) <> (share_id IS NULL)"
        )
    op.create_index("ix_photo_folders_share_id", "photo_folders", ["share_id"])
    op.create_index(
        "ix_photos_share", "photos", ["share_id"], postgresql_where=sa.text("share_id IS NOT NULL")
    )


def downgrade() -> None:
    op.drop_index("ix_photos_share", table_name="photos")
    op.drop_index("ix_photo_folders_share_id", table_name="photo_folders")
    op.execute("DELETE FROM photos WHERE share_id IS NOT NULL")
    op.execute("DELETE FROM photo_folders WHERE share_id IS NOT NULL")
    for table in ("photo_folders", "photos"):
        op.drop_constraint(op.f(f"ck_{table}_order_or_share"), table, type_="check")
        op.alter_column(table, "order_id", existing_type=sa.Uuid(), nullable=False)
        op.drop_column(table, "share_id")
    op.drop_table("shares")
