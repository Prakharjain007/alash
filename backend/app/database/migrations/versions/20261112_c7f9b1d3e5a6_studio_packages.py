"""premade studio packages, and the package a booking was sold as

Revision ID: c7f9b1d3e5a6
Revises: b6e8a0c2d4f5
Create Date: 2026-11-12 19:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "c7f9b1d3e5a6"
down_revision: str | None = "b6e8a0c2d4f5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSON_LIST = sa.text("'[]'::jsonb")


def upgrade() -> None:
    op.create_table(
        "studio_packages",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("studio_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("studios.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("price_paise", sa.BigInteger(), nullable=False),
        sa.Column("description", sa.String(length=1000), nullable=True),
        sa.Column("services", postgresql.JSONB(), server_default=JSON_LIST, nullable=False),
        sa.Column("deliverables", postgresql.JSONB(), server_default=JSON_LIST, nullable=False),
        sa.Column("complimentary", postgresql.JSONB(), server_default=JSON_LIST, nullable=False),
        sa.Column("add_ons", postgresql.JSONB(), server_default=JSON_LIST, nullable=False),
        sa.Column("position", sa.SmallInteger(), nullable=False),
        sa.Column("archived", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("studio_id", "name", name="uq_studio_packages_name"),
    )
    op.create_index("ix_studio_packages_studio_id", "studio_packages", ["studio_id"])
    op.add_column(
        "orders",
        sa.Column(
            "package_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("studio_packages.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )


def downgrade() -> None:
    op.drop_column("orders", "package_id")
    op.drop_index("ix_studio_packages_studio_id", table_name="studio_packages")
    op.drop_table("studio_packages")
