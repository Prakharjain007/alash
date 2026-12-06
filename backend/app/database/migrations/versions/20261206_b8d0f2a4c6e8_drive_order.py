"""Studios arrange their Google Drives in order (owner, 2026-12-06).

The active (default) Drive takes new originals; when it is full the next one in this order takes
over. Existing accounts keep today's order: default first, then oldest.
"""

import sqlalchemy as sa
from alembic import op

revision = "b8d0f2a4c6e8"
down_revision = "a7c9e1f3b5d7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "drive_connections",
        sa.Column("position", sa.SmallInteger(), server_default=sa.text("0"), nullable=False),
    )
    op.execute(
        """
        UPDATE drive_connections AS d
           SET position = o.n
          FROM (SELECT id, (row_number() OVER (PARTITION BY studio_id
                                                ORDER BY is_default DESC, created_at) - 1) AS n
                  FROM drive_connections) AS o
         WHERE o.id = d.id
        """
    )


def downgrade() -> None:
    op.drop_column("drive_connections", "position")
