"""studio public page: profile, channel visit counts, and the service a lead asked about

Revision ID: e3f5a7b9c1d3
Revises: d2e4f6a8c0b2
Create Date: 2026-12-01 10:10:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "e3f5a7b9c1d3"
down_revision: str | None = "d2e4f6a8c0b2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSON_LIST = sa.text("'[]'::jsonb")


def upgrade() -> None:
    op.create_table(
        "studio_profiles",
        sa.Column("studio_id", sa.Uuid(), sa.ForeignKey("studios.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("slug", sa.String(40), nullable=False, unique=True),
        sa.Column("published", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("headline", sa.String(120)),
        sa.Column("about", sa.Text()),
        sa.Column("service_area", sa.String(200)),
        sa.Column("service_ids", postgresql.JSONB(), nullable=False, server_default=JSON_LIST),
        sa.Column("show_prices", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("show_availability", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("daily_capacity", sa.SmallInteger(), nullable=False, server_default=sa.text("1")),
        sa.Column("photos", postgresql.JSONB(), nullable=False, server_default=JSON_LIST),
        sa.Column("reviews", postgresql.JSONB(), nullable=False, server_default=JSON_LIST),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("daily_capacity BETWEEN 1 AND 20", name="capacity_range"),
    )
    op.create_table(
        "profile_visits",
        sa.Column("studio_id", sa.Uuid(), sa.ForeignKey("studios.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("day", sa.Date(), primary_key=True),
        sa.Column("via", sa.String(20), primary_key=True),
        sa.Column("opens", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("starts", sa.Integer(), nullable=False, server_default=sa.text("0")),
    )
    op.add_column("leads", sa.Column("service", sa.String(120)))


def downgrade() -> None:
    op.drop_column("leads", "service")
    op.drop_table("profile_visits")
    op.drop_table("studio_profiles")
