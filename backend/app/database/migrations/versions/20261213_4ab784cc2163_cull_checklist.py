"""Store the studio's wedding photo checklist on the booking."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "4ab784cc2163"
down_revision = "e27fe0f5bce7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("orders", sa.Column("cull_checklist", postgresql.JSONB(), nullable=True))


def downgrade() -> None:
    op.drop_column("orders", "cull_checklist")
