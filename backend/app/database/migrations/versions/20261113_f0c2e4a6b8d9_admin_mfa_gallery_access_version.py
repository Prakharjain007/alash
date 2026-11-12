"""admin authenticator-app step (users.totp_*, sessions.mfa_at) and galleries.access_version

Revision ID: f0c2e4a6b8d9
Revises: f0c2e4a6b8d1
Create Date: 2026-11-13 12:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f0c2e4a6b8d9"
down_revision: str | None = "f0c2e4a6b8d1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("totp_secret", sa.String(length=300), nullable=True))
    op.add_column("users", sa.Column("totp_enabled_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("totp_last_step", sa.BigInteger(), nullable=True))
    op.add_column("sessions", sa.Column("mfa_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "galleries", sa.Column("access_version", sa.Integer(), server_default=sa.text("1"), nullable=False)
    )


def downgrade() -> None:
    op.drop_column("galleries", "access_version")
    op.drop_column("sessions", "mfa_at")
    op.drop_column("users", "totp_last_step")
    op.drop_column("users", "totp_enabled_at")
    op.drop_column("users", "totp_secret")
