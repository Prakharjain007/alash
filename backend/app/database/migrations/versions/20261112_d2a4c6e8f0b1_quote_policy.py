"""quotation payment policy and terms on the business profile

Revision ID: d2a4c6e8f0b1
Revises: c5d7e9a1b3f2
Create Date: 2026-11-12 12:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d2a4c6e8f0b1"
down_revision: str | None = "c5d7e9a1b3f2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("business_profiles", sa.Column("quote_payment_terms", sa.Text(), nullable=True))
    op.add_column("business_profiles", sa.Column("quote_terms", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("business_profiles", "quote_terms")
    op.drop_column("business_profiles", "quote_payment_terms")
