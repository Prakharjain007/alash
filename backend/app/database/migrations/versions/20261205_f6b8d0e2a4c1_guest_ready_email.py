"""Let a guest request one email when gallery indexing finishes."""

import sqlalchemy as sa
from alembic import op

revision = "f6b8d0e2a4c1"
down_revision = "e5a7c9e1f3b5"


def upgrade() -> None:
    op.add_column("guests", sa.Column("ready_email", sa.String(254), nullable=True))


def downgrade() -> None:
    op.drop_column("guests", "ready_email")
