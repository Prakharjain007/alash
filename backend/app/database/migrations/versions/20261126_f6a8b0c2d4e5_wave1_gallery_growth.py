"""wave 1: best-first galleries, sharpness, upload lock, studio QR, VIP people, quotation accept

Revision ID: f6a8b0c2d4e5
Revises: e5f7a9b1c3d4
Create Date: 2026-11-26 10:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f6a8b0c2d4e5"
down_revision: str | None = "e5f7a9b1c3d4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _flag(table: str, name: str) -> None:
    op.add_column(table, sa.Column(name, sa.Boolean(), server_default=sa.text("false"), nullable=False))


def upgrade() -> None:
    # A 0..1 sharpness score made with the web copies; empty for photos processed before this.
    op.add_column("photos", sa.Column("sharpness", sa.Float(), nullable=True))
    _flag("galleries", "best_first")
    _flag("galleries", "uploads_locked")
    _flag("galleries", "on_studio_qr")
    op.add_column("studios", sa.Column("qr_code", sa.String(8), nullable=True))
    op.create_unique_constraint("uq_studios_qr_code", "studios", ["qr_code"])
    _flag("people", "is_vip")
    op.add_column("quotations", sa.Column("client_accepted_version", sa.Integer(), nullable=True))
    op.add_column("quotations", sa.Column("client_accepted_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("quotations", sa.Column("client_accepted_name", sa.String(120), nullable=True))


def downgrade() -> None:
    op.drop_column("quotations", "client_accepted_name")
    op.drop_column("quotations", "client_accepted_at")
    op.drop_column("quotations", "client_accepted_version")
    op.drop_column("people", "is_vip")
    op.drop_constraint("uq_studios_qr_code", "studios", type_="unique")
    op.drop_column("studios", "qr_code")
    op.drop_column("galleries", "on_studio_qr")
    op.drop_column("galleries", "uploads_locked")
    op.drop_column("galleries", "best_first")
    op.drop_column("photos", "sharpness")
