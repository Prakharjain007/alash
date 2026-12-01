"""studio price list: services, deliverables and add-ons with cost and usual price

Revision ID: b0c2d4e6f8a0
Revises: a9b1c3d5e7f9
Create Date: 2026-12-01 10:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b0c2d4e6f8a0"
down_revision: str | None = "a9b1c3d5e7f9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "studio_services",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("studio_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("kind", sa.String(length=12), nullable=False, server_default="service"),
        sa.Column("cost_paise", sa.BigInteger(), nullable=True),
        sa.Column("price_paise", sa.BigInteger(), nullable=True),
        sa.Column("unit", sa.String(length=30), nullable=True),
        sa.Column("archived", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["studio_id"], ["studios.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("studio_id", "name", name="uq_studio_services_name"),
    )
    op.create_index("ix_studio_services_studio_id", "studio_services", ["studio_id"])


def downgrade() -> None:
    op.drop_index("ix_studio_services_studio_id", table_name="studio_services")
    op.drop_table("studio_services")
