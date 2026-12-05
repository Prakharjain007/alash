"""Add mobile MPINs and session-scoped enrollment OTPs."""

import sqlalchemy as sa
from alembic import op

revision = "ac18e6c542f1"
down_revision = "e5a7c9e1f3b5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("mpin_hash", sa.String(255), nullable=True))
    op.add_column("otp_codes", sa.Column("scope", sa.String(48), nullable=False, server_default="login"))


def downgrade() -> None:
    op.drop_column("otp_codes", "scope")
    op.drop_column("users", "mpin_hash")
