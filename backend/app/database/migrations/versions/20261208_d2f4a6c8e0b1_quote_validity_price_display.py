"""Quotations: itemised or total-only pricing (studio default), validity with an expiry reminder (Q4, Q9)."""

import sqlalchemy as sa
from alembic import op

revision = "d2f4a6c8e0b1"
down_revision = "b4d6f8a0c2e9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "studios",
        sa.Column("quote_price_display", sa.String(length=12), server_default="itemised", nullable=False),
    )
    op.create_check_constraint(
        op.f("ck_studios_quote_price_display_known"),
        "studios",
        "quote_price_display IN ('itemised', 'total_only')",
    )
    op.add_column("quotations", sa.Column("valid_until", sa.Date(), nullable=True))
    op.add_column("quotations", sa.Column("expiry_reminded_on", sa.Date(), nullable=True))
    op.create_index(op.f("ix_quotations_valid_until"), "quotations", ["valid_until"], unique=False)
    # Quotes already sent keep the validity printed on their latest sent version.
    op.execute(
        """
        UPDATE quotations q
           SET valid_until = (v.content ->> 'valid_until')::date
          FROM quotation_versions v
         WHERE v.quotation_id = q.id
           AND v.sent_at IS NOT NULL
           AND v.kind = 'built'
           AND v.content ->> 'valid_until' IS NOT NULL
           AND v.version = (
                 SELECT max(s.version) FROM quotation_versions s
                  WHERE s.quotation_id = q.id AND s.sent_at IS NOT NULL
               )
        """
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_quotations_valid_until"), table_name="quotations")
    op.drop_column("quotations", "expiry_reminded_on")
    op.drop_column("quotations", "valid_until")
    op.drop_constraint(op.f("ck_studios_quote_price_display_known"), "studios", type_="check")
    op.drop_column("studios", "quote_price_display")
