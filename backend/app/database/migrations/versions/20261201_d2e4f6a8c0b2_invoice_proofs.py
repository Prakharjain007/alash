"""Client payment claims linked to invoices."""
import sqlalchemy as sa
from alembic import op

revision = "d2e4f6a8c0b2"
down_revision = "c1d3e5f7a9b1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "invoice_proofs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("invoice_id", sa.Uuid(), sa.ForeignKey("invoices.id", ondelete="CASCADE"), nullable=False),
        sa.Column("submission_key", sa.Uuid(), nullable=False),
        sa.Column("amount_paise", sa.BigInteger(), nullable=False),
        sa.Column("paid_on", sa.Date(), nullable=False),
        sa.Column("method", sa.String(20), nullable=False),
        sa.Column("reference", sa.String(120)),
        sa.Column("image", sa.LargeBinary()),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("reviewed_by", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("payment_id", sa.Uuid(), sa.ForeignKey("payments.id", ondelete="SET NULL")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("invoice_id", "submission_key"),
        sa.CheckConstraint("amount_paise > 0", name="positive_amount"),
    )
    op.create_index("ix_invoice_proofs_invoice_id", "invoice_proofs", ["invoice_id"])


def downgrade() -> None:
    op.drop_table("invoice_proofs")
