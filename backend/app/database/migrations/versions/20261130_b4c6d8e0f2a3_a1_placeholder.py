"""billing documents: signature image, quotation numbering and default validity per letterhead;
quotation numbers; a studio terms library

Revision ID: b4c6d8e0f2a3
Revises: a3b5c7d9e1f2
Create Date: 2026-11-30 09:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b4c6d8e0f2a3"
down_revision: str | None = "a3b5c7d9e1f2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("business_profiles", sa.Column("signature_key", sa.String(300), nullable=True))
    op.add_column(
        "business_profiles", sa.Column("quote_prefix", sa.String(20), nullable=False, server_default="QT-")
    )
    op.add_column(
        "business_profiles",
        sa.Column("next_quote_number", sa.Integer(), nullable=False, server_default=sa.text("1")),
    )
    op.add_column(
        "business_profiles",
        sa.Column("quote_valid_days", sa.SmallInteger(), nullable=False, server_default=sa.text("30")),
    )
    op.create_check_constraint(
        op.f("ck_business_profiles_quote_valid_days_range"),
        "business_profiles",
        "quote_valid_days BETWEEN 1 AND 365",
    )
    op.add_column("quotations", sa.Column("number", sa.String(40), nullable=True))
    op.create_table(
        "terms_snippets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("studio_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("position", sa.SmallInteger(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["studio_id"], ["studios.id"], name="fk_terms_snippets_studio_id_studios", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_terms_snippets"),
    )
    op.create_index("ix_terms_snippets_studio_id", "terms_snippets", ["studio_id"])


def downgrade() -> None:
    op.drop_index("ix_terms_snippets_studio_id", table_name="terms_snippets")
    op.drop_table("terms_snippets")
    op.drop_column("quotations", "number")
    op.drop_constraint(
        op.f("ck_business_profiles_quote_valid_days_range"), "business_profiles", type_="check"
    )
    op.drop_column("business_profiles", "quote_valid_days")
    op.drop_column("business_profiles", "next_quote_number")
    op.drop_column("business_profiles", "quote_prefix")
    op.drop_column("business_profiles", "signature_key")
