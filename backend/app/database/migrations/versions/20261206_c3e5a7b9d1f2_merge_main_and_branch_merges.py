"""Joins the two parallel merge migrations (main's 9a04bf51821a and studio-assistant's 6d29e86cf505).

Revision ID: c3e5a7b9d1f2
Revises: 9a04bf51821a, 6d29e86cf505
Create Date: 2026-12-06 22:45:00
"""

from collections.abc import Sequence

revision: str = "c3e5a7b9d1f2"
down_revision: str | Sequence[str] | None = ("9a04bf51821a", "6d29e86cf505")
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
