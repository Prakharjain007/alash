"""Folder ZIP downloads, built by a background job and served from storage.

A ZIP of up to ZIP_LIMIT web copies is ~150 MB and, with watermarks, ~30 s of CPU, so it is never
built in a request. The request works out which photos the visitor may download (and the
watermark), names the archive by a hash of exactly that, and either hands back a short-lived
storage link (R2: no egress fees, and the bytes never pass through our servers) or queues the
build. The same archive is reused by everyone who asks for the same photos that day; archives are
kept in a per-day prefix and deleted after a few days by hourly maintenance.
"""

import asyncio
import hashlib
import tempfile
import uuid
import zipfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

import structlog
from sqlalchemy import select

from app.database.session import session_factory
from app.features.media.models import Photo
from app.integrations.storage import get_storage
from app.jobs.queue import enqueue

log = structlog.get_logger(__name__)

ZIP_PREFIX = "zips"
KEEP_DAYS = 2  # archives older than this are deleted
LINK_SECONDS = 900


def zip_key(
    gallery_id: uuid.UUID,
    photo_ids: list[uuid.UUID],
    watermark: str | None,
    now: datetime,
    width: int | None = None,
) -> str:
    parts = [watermark or "", *map(str, photo_ids)] + ([f"w{width}"] if width else [])
    digest = hashlib.sha256("|".join(parts).encode()).hexdigest()[:40]
    return f"{ZIP_PREFIX}/{now:%Y%m%d}/{gallery_id}/{digest}.zip"


async def ready_or_queue(
    key: str, photo_ids: list[uuid.UUID], watermark: str | None, width: int | None = None
) -> bool:
    """True when the archive exists; otherwise queues its build (once) and returns False."""
    storage = get_storage()
    if await storage.head(key) is not None:
        return True
    await enqueue(
        "gallery.build_zip",
        lock=f"zip:{key}",
        key=key,
        photo_ids=[str(p) for p in photo_ids],
        watermark=watermark,
        width=width,
    )
    return await storage.head(key) is not None  # eager mode (dev, tests) builds it right away


async def build_zip(key: str, photo_ids: list[str], watermark: str | None, width: int | None = None) -> None:
    """Background job: writes the archive one photo at a time to a temp file, then uploads it.
    `width` scales the copies down (guests limited to the social size)."""
    from app.features.gallery.images import logo_bytes, render

    storage = get_storage()
    if await storage.head(key) is not None:
        return
    ids = [uuid.UUID(p) for p in photo_ids]
    async with session_factory()() as db:
        rows = {
            r.id: r
            for r in (
                await db.execute(
                    select(Photo.id, Photo.display_key, Photo.original_filename).where(Photo.id.in_(ids))
                )
            ).all()
        }
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "photos.zip"
        added = 0
        with zipfile.ZipFile(path, "w", zipfile.ZIP_STORED) as archive:
            for pid in ids:
                row = rows.get(pid)
                if row is None or not row.display_key:
                    continue  # deleted since the request
                try:
                    data = await storage.get(row.display_key)
                except FileNotFoundError:
                    continue
                if watermark or width:
                    logo = await logo_bytes(watermark) if watermark else None
                    data = await asyncio.to_thread(render, data, text=watermark, width=width, logo=logo)
                added += 1
                name = f"{added:04d}-{row.original_filename.rsplit('.', 1)[0]}.webp"
                await asyncio.to_thread(archive.writestr, name, data)
        await storage.put_file(key, path, "application/zip")
    log.info("zip_built", photos=added)


async def delete_old_zips(now: datetime | None = None) -> int:
    """Removes archives from the days before the last KEEP_DAYS (a week back, so a missed run
    still catches up)."""
    now = now or datetime.now(UTC)
    storage = get_storage()
    removed = 0
    for days in range(KEEP_DAYS, KEEP_DAYS + 7):
        removed += await storage.delete_prefix(f"{ZIP_PREFIX}/{now - timedelta(days=days):%Y%m%d}/")
    return removed
