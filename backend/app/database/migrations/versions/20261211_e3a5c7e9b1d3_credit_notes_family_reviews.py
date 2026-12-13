"""GST credit notes with refunds as negative payments (B6) and family reviews after delivery (M3), 2026-12-11."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "e3a5c7e9b1d3"
down_revision = "d2f4b6a8c0e1"
branch_labels = None
depends_on = None


def _stamps() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    ]


def upgrade() -> None:
    op.add_column(
        "business_profiles",
        sa.Column("credit_note_prefix", sa.String(20), nullable=False, server_default="CN-"),
    )
    op.add_column(
        "business_profiles",
        sa.Column("next_credit_note_number", sa.Integer(), nullable=False, server_default=sa.text("1")),
    )
    op.create_table(
        "credit_notes",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("studio_id", sa.Uuid(), sa.ForeignKey("studios.id", ondelete="CASCADE"), nullable=False),
        sa.Column(
            "business_profile_id",
            sa.Uuid(),
            sa.ForeignKey("business_profiles.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("invoice_id", sa.Uuid(), sa.ForeignKey("invoices.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("client_id", sa.Uuid(), sa.ForeignKey("clients.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("order_id", sa.Uuid(), sa.ForeignKey("orders.id", ondelete="SET NULL")),
        sa.Column("number", sa.String(40), nullable=False),
        sa.Column("issue_date", sa.Date(), nullable=False),
        sa.Column("reason", sa.String(300), nullable=False),
        sa.Column("by_rate", postgresql.JSONB(), nullable=False),
        sa.Column("taxable_paise", sa.BigInteger(), nullable=False),
        sa.Column("cgst_paise", sa.BigInteger(), nullable=False),
        sa.Column("sgst_paise", sa.BigInteger(), nullable=False),
        sa.Column("igst_paise", sa.BigInteger(), nullable=False),
        sa.Column("total_paise", sa.BigInteger(), nullable=False),
        sa.Column("created_by", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        *_stamps(),
        sa.UniqueConstraint("business_profile_id", "number"),
        sa.CheckConstraint("total_paise > 0", name="total_positive"),
    )
    op.create_index("ix_credit_notes_invoice_id", "credit_notes", ["invoice_id"])
    op.create_index("ix_credit_notes_studio_issue", "credit_notes", ["studio_id", "issue_date"])
    op.add_column(
        "payments",
        sa.Column(
            "credit_note_id",
            sa.Uuid(),
            sa.ForeignKey("credit_notes.id", ondelete="RESTRICT", name="fk_payments_credit_note_id_credit_notes"),
        ),
    )
    op.create_index("ix_payments_credit_note_id", "payments", ["credit_note_id"])
    op.drop_constraint("amount_positive", "payments", type_="check")
    op.create_check_constraint(
        "amount_positive",
        "payments",
        "amount_paise > 0 OR (amount_paise < 0 AND credit_note_id IS NOT NULL)",
    )
    op.create_table(
        "family_reviews",
        sa.Column(
            "order_id", sa.Uuid(), sa.ForeignKey("orders.id", ondelete="CASCADE"), primary_key=True
        ),
        sa.Column("studio_id", sa.Uuid(), sa.ForeignKey("studios.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("rating", sa.SmallInteger(), nullable=False),
        sa.Column("text", sa.String(600)),
        sa.Column("status", sa.String(10), nullable=False, server_default="pending"),
        *_stamps(),
        sa.CheckConstraint("rating BETWEEN 1 AND 5", name="rating_range"),
        sa.CheckConstraint("status IN ('pending', 'approved', 'hidden')", name="status_valid"),
    )
    op.create_index("ix_family_reviews_studio_id", "family_reviews", ["studio_id"])


def downgrade() -> None:
    op.drop_index("ix_family_reviews_studio_id", "family_reviews")
    op.drop_table("family_reviews")
    op.execute("DELETE FROM payments WHERE credit_note_id IS NOT NULL")
    op.drop_constraint("amount_positive", "payments", type_="check")
    op.create_check_constraint("amount_positive", "payments", "amount_paise > 0")
    op.drop_index("ix_payments_credit_note_id", "payments")
    op.drop_column("payments", "credit_note_id")
    op.drop_index("ix_credit_notes_studio_issue", "credit_notes")
    op.drop_index("ix_credit_notes_invoice_id", "credit_notes")
    op.drop_table("credit_notes")
    op.drop_column("business_profiles", "next_credit_note_number")
    op.drop_column("business_profiles", "credit_note_prefix")
