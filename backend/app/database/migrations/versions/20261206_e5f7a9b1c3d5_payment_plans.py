"""Payment plans (instalments) and the family's "I've paid" reports on bookings (owner, 2026-12-06)."""

import sqlalchemy as sa
from alembic import op

revision = "e5f7a9b1c3d5"
down_revision = "c3d4e5f6a7b8"
branch_labels = None
depends_on = None


def _stamps() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    ]


def upgrade() -> None:
    op.create_table(
        "payment_plan_items",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("studio_id", sa.Uuid(), sa.ForeignKey("studios.id", ondelete="CASCADE"), nullable=False),
        sa.Column("order_id", sa.Uuid(), sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("label", sa.String(80), nullable=False),
        sa.Column("due_on", sa.Date()),
        sa.Column("amount_paise", sa.BigInteger(), nullable=False),
        sa.Column("position", sa.SmallInteger(), nullable=False),
        *_stamps(),
        sa.CheckConstraint("amount_paise > 0", name="amount_positive"),
    )
    op.create_index("ix_payment_plan_items_order_id", "payment_plan_items", ["order_id"])
    op.create_table(
        "payment_reports",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("studio_id", sa.Uuid(), sa.ForeignKey("studios.id", ondelete="CASCADE"), nullable=False),
        sa.Column("order_id", sa.Uuid(), sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column(
            "plan_item_id", sa.Uuid(), sa.ForeignKey("payment_plan_items.id", ondelete="SET NULL")
        ),
        sa.Column("submission_key", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("amount_paise", sa.BigInteger(), nullable=False),
        sa.Column("paid_on", sa.Date(), nullable=False),
        sa.Column("method", sa.String(20), nullable=False),
        sa.Column("reference", sa.String(120)),
        sa.Column("image", sa.LargeBinary()),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("reviewed_by", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("payment_id", sa.Uuid(), sa.ForeignKey("payments.id", ondelete="SET NULL")),
        *_stamps(),
        sa.UniqueConstraint("order_id", "submission_key"),
        sa.CheckConstraint("amount_paise > 0", name="amount_positive"),
    )
    op.create_index("ix_payment_reports_order_id", "payment_reports", ["order_id"])


def downgrade() -> None:
    op.drop_table("payment_reports")
    op.drop_table("payment_plan_items")
