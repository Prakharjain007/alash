"""subscription lifecycle: checkouts, cancel at period end, grace, placeholder prices

Revision ID: b2c4d6e8f0a3
Revises: a1d3f5b7c9e0
Create Date: 2026-11-14 10:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b2c4d6e8f0a3"
down_revision: str | None = "a1d3f5b7c9e0"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "plans", sa.Column("price_placeholder", sa.Boolean(), server_default=sa.text("false"), nullable=False)
    )
    op.add_column(
        "ai_packs",
        sa.Column("price_placeholder", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )
    op.add_column(
        "subscriptions",
        sa.Column("cancel_at_period_end", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )
    op.add_column("subscriptions", sa.Column("grace_ends_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("subscriptions", sa.Column("scheduled_plan_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        op.f("fk_subscriptions_scheduled_plan_id_plans"),
        "subscriptions",
        "plans",
        ["scheduled_plan_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_table(
        "subscription_checkouts",
        sa.Column("studio_id", sa.Uuid(), nullable=False),
        sa.Column("plan_id", sa.Uuid(), nullable=False),
        sa.Column("razorpay_subscription_id", sa.String(length=60), nullable=False),
        sa.Column("kind", sa.String(length=10), nullable=False),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("upfront_paise", sa.BigInteger(), server_default=sa.text("0"), nullable=False),
        sa.Column("upfront_gst_paise", sa.BigInteger(), server_default=sa.text("0"), nullable=False),
        sa.Column("status", sa.String(length=10), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["studio_id"],
            ["studios.id"],
            name=op.f("fk_subscription_checkouts_studio_id_studios"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["plan_id"],
            ["plans.id"],
            name=op.f("fk_subscription_checkouts_plan_id_plans"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_subscription_checkouts")),
        sa.UniqueConstraint(
            "razorpay_subscription_id", name=op.f("uq_subscription_checkouts_razorpay_subscription_id")
        ),
    )
    op.create_index(
        op.f("ix_subscription_checkouts_studio_id"), "subscription_checkouts", ["studio_id"], unique=False
    )
    # PLACEHOLDER PRICES, not decided (CLAUDE.md: pricing is open). They let the purchase flow run
    # end to end in test mode; production refuses to sell a plan whose price is still a
    # placeholder. Saving a plan or pack in the super-admin confirms its price. Values already set
    # by the admin are left alone.
    op.execute(
        "UPDATE plans SET price_paise = 0, price_placeholder = true WHERE code = 'free' AND price_paise IS NULL"
    )
    op.execute(
        "UPDATE plans SET price_paise = 999900, price_placeholder = true WHERE code = 'studio' AND price_paise IS NULL"
    )
    op.execute(
        "UPDATE plans SET price_paise = 1999900, price_placeholder = true "
        "WHERE code = 'studio_ai' AND price_paise IS NULL"
    )
    op.execute(
        "UPDATE ai_packs SET price_paise = 299900, price_placeholder = true WHERE code = 'ai_5' AND price_paise IS NULL"
    )
    op.execute(
        "UPDATE ai_packs SET price_paise = 999900, price_placeholder = true WHERE code = 'ai_20' AND price_paise IS NULL"
    )


def downgrade() -> None:
    op.execute("UPDATE plans SET price_paise = NULL WHERE price_placeholder")
    op.execute("UPDATE ai_packs SET price_paise = NULL WHERE price_placeholder")
    op.drop_index(op.f("ix_subscription_checkouts_studio_id"), table_name="subscription_checkouts")
    op.drop_table("subscription_checkouts")
    op.drop_constraint(op.f("fk_subscriptions_scheduled_plan_id_plans"), "subscriptions", type_="foreignkey")
    op.drop_column("subscriptions", "scheduled_plan_id")
    op.drop_column("subscriptions", "grace_ends_at")
    op.drop_column("subscriptions", "cancel_at_period_end")
    op.drop_column("ai_packs", "price_placeholder")
    op.drop_column("plans", "price_placeholder")
