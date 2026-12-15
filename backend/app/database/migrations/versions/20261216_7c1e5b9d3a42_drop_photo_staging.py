"""Drop photos.staging_key: originals no longer pass through R2 staging (ADR 0018).

Refuses to run while any photo is still staged: the release before this one forwards those to
Drive (`media.forward_to_drive`). Deploy that release and let the queue drain first.
"""

import sqlalchemy as sa
from alembic import op

revision = "7c1e5b9d3a42"
down_revision = "6b2d4f8a1c37"
branch_labels = None
depends_on = None


def upgrade() -> None:
    staged = op.get_bind().scalar(sa.text("SELECT count(*) FROM photos WHERE staging_key IS NOT NULL"))
    if staged:
        raise RuntimeError(
            f"{staged} photo(s) still have their original in R2 staging. Run the previous release until "
            "media.forward_to_drive has moved them to Drive, then migrate again."
        )
    op.drop_column("photos", "staging_key")


def downgrade() -> None:
    op.add_column("photos", sa.Column("staging_key", sa.String(length=300), nullable=True))
