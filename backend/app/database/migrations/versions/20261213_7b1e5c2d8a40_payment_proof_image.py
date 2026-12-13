"""Add a screenshot or photo of the payment to recorded payments."""

import sqlalchemy as sa
from alembic import op

revision = "7b1e5c2d8a40"
down_revision = "4d920ca53a19"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("payments", sa.Column("proof_image", sa.LargeBinary(), nullable=True))


def downgrade() -> None:
    op.drop_column("payments", "proof_image")
