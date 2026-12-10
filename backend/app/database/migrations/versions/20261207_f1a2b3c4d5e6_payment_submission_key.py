"""Payments carry the recording form's random id so a double tap or retry gives one receipt."""

import sqlalchemy as sa
from alembic import op

revision = "f1a2b3c4d5e6"
down_revision = "c3e5a7b9d1f2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("payments", sa.Column("submission_key", sa.Uuid(), nullable=True))
    # NULLs are distinct in a unique constraint, so payments without a key are unaffected.
    op.create_unique_constraint(
        "uq_payments_studio_id_submission_key", "payments", ["studio_id", "submission_key"]
    )


def downgrade() -> None:
    op.drop_constraint("uq_payments_studio_id_submission_key", "payments", type_="unique")
    op.drop_column("payments", "submission_key")
