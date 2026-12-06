"""merge guest ready email and payment plans

Revision ID: 051a60223d44
Revises: f6b8d0e2a4c1, e5f7a9b1c3d5
Create Date: 2026-12-06 15:15:35.039910
"""

from collections.abc import Sequence


revision: str = "051a60223d44"
down_revision: str | Sequence[str] | None = ("f6b8d0e2a4c1", "e5f7a9b1c3d5")
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
