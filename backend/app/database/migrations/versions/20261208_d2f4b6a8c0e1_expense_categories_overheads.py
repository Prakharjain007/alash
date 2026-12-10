"""Studio expense categories and monthly overheads for the studio-level P&L (R6, 2026-12-08)."""

import sqlalchemy as sa
from alembic import op

revision = "d2f4b6a8c0e1"
down_revision = "d2f4a6c8e0b1"
branch_labels = None
depends_on = None


def _stamps() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    ]


def upgrade() -> None:
    op.create_table(
        "expense_categories",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("studio_id", sa.Uuid(), sa.ForeignKey("studios.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(40), nullable=False),
        sa.Column("archived", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        *_stamps(),
        sa.UniqueConstraint("studio_id", "name", name="uq_expense_categories_name"),
    )
    op.create_index("ix_expense_categories_studio_id", "expense_categories", ["studio_id"])
    op.add_column(
        "expenses",
        sa.Column(
            "custom_category_id",
            sa.Uuid(),
            sa.ForeignKey(
                "expense_categories.id",
                ondelete="SET NULL",
                name="fk_expenses_custom_category_id_expense_categories",
            ),
        ),
    )
    op.create_table(
        "overheads",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("studio_id", sa.Uuid(), sa.ForeignKey("studios.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("category", sa.String(20), nullable=False),
        sa.Column(
            "custom_category_id", sa.Uuid(), sa.ForeignKey("expense_categories.id", ondelete="SET NULL")
        ),
        sa.Column("amount_paise", sa.BigInteger(), nullable=False),
        sa.Column("starts_on", sa.Date(), nullable=False),
        sa.Column("ends_on", sa.Date()),
        *_stamps(),
        sa.CheckConstraint("amount_paise > 0", name="amount_positive"),
    )
    op.create_index("ix_overheads_studio_id", "overheads", ["studio_id"])


def downgrade() -> None:
    op.drop_index("ix_overheads_studio_id", table_name="overheads")
    op.drop_table("overheads")
    op.drop_column("expenses", "custom_category_id")
    op.drop_index("ix_expense_categories_studio_id", table_name="expense_categories")
    op.drop_table("expense_categories")
