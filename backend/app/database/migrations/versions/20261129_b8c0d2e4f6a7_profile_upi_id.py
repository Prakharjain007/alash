"""business profile UPI ID: a QR on invoices for the exact balance

Revision ID: b8c0d2e4f6a7
Revises: a7b9c1d3e5f6
Create Date: 2026-11-29 12:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b8c0d2e4f6a7"
down_revision: str | None = "a7b9c1d3e5f6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("business_profiles", sa.Column("upi_id", sa.String(length=255), nullable=True))


def downgrade() -> None:
    op.drop_column("business_profiles", "upi_id")
