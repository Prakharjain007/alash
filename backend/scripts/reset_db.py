"""Drops and recreates the public schema, then applies all migrations.

For disposable databases only: refuses any database whose name doesn't end in _test or _e2e.

    export DATABASE_URL=postgresql+asyncpg://studio@localhost:5433/studio_e2e
    uv run python scripts/reset_db.py
"""

import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import create_engine, text

url = os.environ["DATABASE_URL"]
name = url.rsplit("/", 1)[-1].split("?")[0]
if not name.endswith(("_test", "_e2e")):
    sys.exit(f"Refusing to reset '{name}': only *_test or *_e2e databases can be reset.")

engine = create_engine(url.replace("+asyncpg", "+psycopg"), isolation_level="AUTOCOMMIT")
with engine.connect() as conn:
    conn.execute(text("DROP SCHEMA public CASCADE"))
    conn.execute(text("CREATE SCHEMA public"))
engine.dispose()
subprocess.run(
    [sys.executable, "-m", "alembic", "upgrade", "head"],
    cwd=Path(__file__).resolve().parents[1],
    check=True,
)
print(f"reset {name}")
