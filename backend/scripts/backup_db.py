"""Stores a database dump read from stdin in R2 (backups/db/<UTC yyyy-mm-dd-hhmm>.dump).

Run by deploy/backup.sh: `pg_dump --format=custom | docker compose run --rm -T backup`.
The dump goes to a temp file first, so a large database never sits in memory.
"""

import asyncio
import shutil
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.integrations.storage import get_storage

MAGIC = b"PGDMP"  # every custom-format dump starts with this


async def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "studio.dump"
        with path.open("wb") as out:
            shutil.copyfileobj(sys.stdin.buffer, out, length=1 << 20)
        with path.open("rb") as dump:
            if dump.read(len(MAGIC)) != MAGIC:
                print("backup failed: stdin is not a pg_dump custom-format dump", file=sys.stderr)
                return 1
        key = f"backups/db/{datetime.now(UTC):%Y-%m-%d-%H%M}.dump"
        await get_storage().put_file(key, path, "application/octet-stream")
        print(f"backup stored: {key} ({path.stat().st_size / 1e6:.1f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
