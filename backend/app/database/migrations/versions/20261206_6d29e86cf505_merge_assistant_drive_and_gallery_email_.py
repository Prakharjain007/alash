"""Merge assistant Drive and gallery email migrations

Revision ID: 6d29e86cf505
Revises: e84dce510f7a, f6b8d0e2a4c1
Create Date: 2026-12-06 22:19:29.329536
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = '6d29e86cf505'
down_revision: str | None = ('e84dce510f7a', 'f6b8d0e2a4c1')
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
