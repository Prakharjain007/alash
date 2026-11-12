"""galleries.album_id: the album ID typed with the shoot date, separate from the link code

Revision ID: e9b1d3f5a7c8
Revises: d8a0c2e4f6b7
Create Date: 2026-11-13 10:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e9b1d3f5a7c8"
down_revision: str | None = "d8a0c2e4f6b7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Same alphabet as new gallery codes (no 0/O or 1/I).
_FILL = """
UPDATE galleries SET album_id = (
    SELECT string_agg(substr('ABCDEFGHJKLMNPQRSTUVWXYZ23456789', 1 + floor(random() * 32)::int, 1), '')
    FROM generate_series(1, 8)
    WHERE galleries.id IS NOT NULL
)
"""


def upgrade() -> None:
    op.add_column("galleries", sa.Column("album_id", sa.String(length=12), nullable=True))
    # Existing galleries get a fresh album ID: their link code was their album ID, and it is in
    # every link they shared. Studios using "album ID + date" share the new ID with the couple.
    op.execute(_FILL)
    op.alter_column("galleries", "album_id", nullable=False)


def downgrade() -> None:
    op.drop_column("galleries", "album_id")
