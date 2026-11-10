"""face quality gate

Revision ID: f4c3a9d2b1e7
Revises: ced8bf4a4e47
Create Date: 2026-11-10 09:00:00
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = 'f4c3a9d2b1e7'
down_revision: str | None = 'ced8bf4a4e47'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column('faces', sa.Column('quality', sa.Float(), server_default='1', nullable=False))
    op.add_column('faces', sa.Column('matchable', sa.Boolean(), server_default='true', nullable=False))


def downgrade() -> None:
    op.drop_column('faces', 'matchable')
    op.drop_column('faces', 'quality')
