"""Each invoice keeps the look it was issued with (owner, 2026-12-06).

Existing invoices are frozen at the studio's current look, so a later template change never
reprints invoices families already have.
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "a7c9e1f3b5d7"
down_revision = "e5f7a9b1c3d5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("invoices", sa.Column("look", JSONB()))
    op.execute(
        """
        UPDATE invoices AS i
           SET look = jsonb_build_object(
                 'layout', COALESCE(s.invoice_layout, '{}'::jsonb),
                 'brand', s.brand_color)
          FROM studios AS s
         WHERE s.id = i.studio_id
        """
    )


def downgrade() -> None:
    op.drop_column("invoices", "look")
