"""procrastinate job queue schema (ADR 0003)

Applies the Procrastinate 3.10.0 schema from a pinned SQL file so this migration never
changes when the library is upgraded. Later Procrastinate upgrades ship their own
migration SQL, which must be added as new Alembic revisions.

Revision ID: a1c0b2d3e4f5
Revises: 14fffb5438e7
Create Date: 2026-11-09
"""
from collections.abc import Sequence
from pathlib import Path

from alembic import op
from sqlalchemy.util import await_only

revision: str = "a1c0b2d3e4f5"
down_revision: str | None = "14fffb5438e7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_SQL = Path(__file__).resolve().parent.parent / "sql" / "procrastinate_3_10_0.sql"


def upgrade() -> None:
    # asyncpg runs multi-statement scripts only through its simple-query path.
    driver = op.get_bind().connection.driver_connection
    await_only(driver.execute(_SQL.read_text(encoding="utf-8")))


def downgrade() -> None:
    raise NotImplementedError("The job queue schema is not reversible; restore from a backup instead.")
