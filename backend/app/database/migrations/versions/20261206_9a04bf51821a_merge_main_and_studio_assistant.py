"""Merge main (guest ready email, payment plans) with studio-assistant (Drive order, assistant history).

Revision ID: 9a04bf51821a
Revises: 051a60223d44, e84dce510f7a
Create Date: 2026-12-06 15:47:24.287260
"""

from collections.abc import Sequence

revision: str = "9a04bf51821a"
down_revision: str | Sequence[str] | None = ("051a60223d44", "e84dce510f7a")
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
