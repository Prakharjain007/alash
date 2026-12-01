"""suppliers, GST on expense bills, auditor email for the GST report

Revision ID: a5b7c9d1e3f5
Revises: f4a6b8c0d2e4
Create Date: 2026-12-01 11:10:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a5b7c9d1e3f5"
down_revision: str | None = "f4a6b8c0d2e4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "suppliers",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("studio_id", sa.Uuid(), sa.ForeignKey("studios.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("category", sa.String(60)),
        sa.Column("phone", sa.String(20)),
        sa.Column("gstin", sa.String(15)),
        sa.Column("notes", sa.String(500)),
        sa.Column("archived", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("studio_id", "name", name="uq_suppliers_name"),
    )
    op.create_index("ix_suppliers_studio_id", "suppliers", ["studio_id"])
    op.add_column(
        "expenses",
        sa.Column("supplier_id", sa.Uuid(), sa.ForeignKey("suppliers.id", ondelete="SET NULL"), nullable=True),
    )
    op.create_index("ix_expenses_supplier_id", "expenses", ["supplier_id"])
    op.add_column("expenses", sa.Column("gst_paise", sa.BigInteger(), nullable=False, server_default="0"))
    op.add_column("expenses", sa.Column("bill_number", sa.String(40)))
    op.add_column("studios", sa.Column("auditor_email", sa.String(254)))
    op.add_column("studios", sa.Column("gst_reminded_month", sa.String(7)))


def downgrade() -> None:
    op.drop_column("studios", "gst_reminded_month")
    op.drop_column("studios", "auditor_email")
    op.drop_column("expenses", "bill_number")
    op.drop_column("expenses", "gst_paise")
    op.drop_index("ix_expenses_supplier_id", "expenses")
    op.drop_column("expenses", "supplier_id")
    op.drop_index("ix_suppliers_studio_id", "suppliers")
    op.drop_table("suppliers")
