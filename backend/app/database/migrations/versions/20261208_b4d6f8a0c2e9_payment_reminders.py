"""Payment reminders that follow the plan, plan presets and payer names (beat-Wedza B1, B8, B10)."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "b4d6f8a0c2e9"
down_revision = "a7c9e1b3d5f7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "studios",
        sa.Column(
            "payment_reminder_rule",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
    )
    op.add_column(
        "studios",
        sa.Column(
            "payment_plan_presets",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
    )
    op.add_column("payments", sa.Column("payer_name", sa.String(length=120), nullable=True))
    op.create_table(
        "payment_reminders",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("studio_id", sa.Uuid(), nullable=False),
        sa.Column("order_id", sa.Uuid(), nullable=False),
        sa.Column("plan_item_id", sa.Uuid(), nullable=False),
        sa.Column("step", sa.SmallInteger(), nullable=False),
        sa.Column("remind_on", sa.Date(), nullable=False),
        sa.Column("amount_paise", sa.BigInteger(), nullable=False),
        sa.Column("status", sa.String(length=12), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sent_by", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["studio_id"], ["studios.id"], name="fk_payment_reminders_studio_id_studios", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["order_id"], ["orders.id"], name="fk_payment_reminders_order_id_orders", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["plan_item_id"],
            ["payment_plan_items.id"],
            name="fk_payment_reminders_plan_item_id_payment_plan_items",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["sent_by"], ["users.id"], name="fk_payment_reminders_sent_by_users", ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_payment_reminders"),
        sa.UniqueConstraint("plan_item_id", "step", name="uq_payment_reminders_plan_item_id_step"),
        sa.CheckConstraint("amount_paise > 0", name="ck_payment_reminders_amount_positive"),
    )
    op.create_index("ix_payment_reminders_order_id", "payment_reminders", ["order_id"])
    op.create_index("ix_payment_reminders_studio_status", "payment_reminders", ["studio_id", "status"])


def downgrade() -> None:
    op.drop_index("ix_payment_reminders_studio_status", table_name="payment_reminders")
    op.drop_index("ix_payment_reminders_order_id", table_name="payment_reminders")
    op.drop_table("payment_reminders")
    op.drop_column("payments", "payer_name")
    op.drop_column("studios", "payment_plan_presets")
    op.drop_column("studios", "payment_reminder_rule")
