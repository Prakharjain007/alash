"""automatic invoices: studio switch, letterhead GST defaults, auto-managed invoices

Revision ID: d8a0c2e4f6b7
Revises: c7f9b1d3e5a6
Create Date: 2026-11-12 21:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d8a0c2e4f6b7"
down_revision: str | None = "c7f9b1d3e5a6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "studios",
        sa.Column("auto_invoice_on_booking", sa.Boolean(), server_default=sa.text("true"), nullable=False),
    )
    op.add_column(
        "business_profiles",
        sa.Column("default_tax_mode", sa.String(length=10), server_default="exclusive", nullable=False),
    )
    op.add_column(
        "business_profiles",
        sa.Column("default_gst_rate", sa.SmallInteger(), server_default="18", nullable=False),
    )
    # Letterheads without a GSTIN can't charge GST, so their automatic invoices carry none.
    op.execute("UPDATE business_profiles SET default_tax_mode = 'none' WHERE gstin IS NULL")
    op.create_check_constraint(
        op.f("ck_business_profiles_default_gst_rate_allowed"),
        "business_profiles",
        "default_gst_rate IN (0, 5, 12, 18, 28)",
    )
    op.add_column(
        "invoices",
        sa.Column("auto_managed", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )
    op.add_column("invoices", sa.Column("source_total_paise", sa.BigInteger(), nullable=True))
    op.execute(
        "UPDATE invoices i SET source_total_paise = o.total_amount_paise FROM orders o WHERE o.id = i.order_id"
    )


def downgrade() -> None:
    op.drop_column("invoices", "source_total_paise")
    op.drop_column("invoices", "auto_managed")
    op.drop_constraint(
        op.f("ck_business_profiles_default_gst_rate_allowed"), "business_profiles", type_="check"
    )
    op.drop_column("business_profiles", "default_gst_rate")
    op.drop_column("business_profiles", "default_tax_mode")
    op.drop_column("studios", "auto_invoice_on_booking")
