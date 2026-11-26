"""studio country (India or US pilot) and plain tax rates with decimals outside India

Revision ID: d4e6f8a0b2c3
Revises: c3d5e7f9a1b2
Create Date: 2026-11-20 18:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d4e6f8a0b2c3"
down_revision: str | None = "c3d5e7f9a1b2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

RATE = sa.Numeric(5, 2, asdecimal=False)


def upgrade() -> None:
    op.add_column("studios", sa.Column("country", sa.String(2), server_default="IN", nullable=False))
    op.create_check_constraint(op.f("ck_studios_country_supported"), "studios", "country IN ('IN', 'US')")

    op.drop_constraint(op.f("ck_invoice_lines_gst_rate_allowed"), "invoice_lines", type_="check")
    op.alter_column("invoice_lines", "gst_rate", type_=RATE, existing_nullable=False)
    op.create_check_constraint(
        op.f("ck_invoice_lines_gst_rate_range"), "invoice_lines", "gst_rate BETWEEN 0 AND 30"
    )

    op.drop_constraint(
        op.f("ck_business_profiles_default_gst_rate_allowed"), "business_profiles", type_="check"
    )
    op.alter_column(
        "business_profiles", "default_gst_rate", type_=RATE, existing_nullable=False, server_default="18"
    )
    op.create_check_constraint(
        op.f("ck_business_profiles_default_gst_rate_range"),
        "business_profiles",
        "default_gst_rate BETWEEN 0 AND 30",
    )


def downgrade() -> None:
    # Only safe while every rate is still a GST slab (no US studio has billed yet).
    op.drop_constraint(
        op.f("ck_business_profiles_default_gst_rate_range"), "business_profiles", type_="check"
    )
    op.alter_column(
        "business_profiles",
        "default_gst_rate",
        type_=sa.SmallInteger(),
        existing_nullable=False,
        server_default="18",
        postgresql_using="default_gst_rate::smallint",
    )
    op.create_check_constraint(
        op.f("ck_business_profiles_default_gst_rate_allowed"),
        "business_profiles",
        "default_gst_rate IN (0, 5, 12, 18, 28)",
    )
    op.drop_constraint(op.f("ck_invoice_lines_gst_rate_range"), "invoice_lines", type_="check")
    op.alter_column(
        "invoice_lines",
        "gst_rate",
        type_=sa.SmallInteger(),
        existing_nullable=False,
        postgresql_using="gst_rate::smallint",
    )
    op.create_check_constraint(
        op.f("ck_invoice_lines_gst_rate_allowed"), "invoice_lines", "gst_rate IN (0, 5, 12, 18, 28)"
    )
    op.drop_constraint(op.f("ck_studios_country_supported"), "studios", type_="check")
    op.drop_column("studios", "country")
