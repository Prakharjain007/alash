"""quotation maker: built versions, sent state, booking stamp, accepted version

Revision ID: c5d7e9a1b3f2
Revises: b8e1f0a2c9d4
Create Date: 2026-11-11 12:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "c5d7e9a1b3f2"
down_revision: str | None = "b8e1f0a2c9d4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("quotations", sa.Column("accepted_version", sa.Integer(), nullable=True))
    op.add_column(
        "quotation_versions", sa.Column("kind", sa.String(length=8), server_default="pdf", nullable=False)
    )
    op.alter_column("quotation_versions", "file_key", existing_type=sa.String(length=300), nullable=True)
    op.alter_column("quotation_versions", "file_size", existing_type=sa.Integer(), server_default="0")
    op.add_column("quotation_versions", sa.Column("content", postgresql.JSONB(), nullable=True))
    op.add_column("quotation_versions", sa.Column("total_paise", sa.BigInteger(), nullable=True))
    op.add_column("quotation_versions", sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("quotation_versions", sa.Column("booking_stamp", sa.String(length=64), nullable=True))
    # Existing uploads were shared when uploaded, so they count as sent.
    op.execute("UPDATE quotation_versions SET sent_at = created_at")
    op.create_check_constraint(
        "ck_quotation_versions_source",
        "quotation_versions",
        "(kind = 'built' AND content IS NOT NULL) OR (kind <> 'built' AND file_key IS NOT NULL)",
    )


def downgrade() -> None:
    op.drop_constraint("ck_quotation_versions_source", "quotation_versions", type_="check")
    op.execute("DELETE FROM quotation_versions WHERE kind = 'built'")
    op.drop_column("quotation_versions", "booking_stamp")
    op.drop_column("quotation_versions", "sent_at")
    op.drop_column("quotation_versions", "total_paise")
    op.drop_column("quotation_versions", "content")
    op.alter_column("quotation_versions", "file_size", existing_type=sa.Integer(), server_default=None)
    op.alter_column("quotation_versions", "file_key", existing_type=sa.String(length=300), nullable=False)
    op.drop_column("quotation_versions", "kind")
    op.drop_column("quotations", "accepted_version")
