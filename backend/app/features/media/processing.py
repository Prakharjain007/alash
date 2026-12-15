"""Makes the web copies of an uploaded photo (background job `media.process_photo`).

- thumbnail: 400 px on the long edge, WebP
- display copy: 2048 px on the long edge, WebP (watermarks are applied at delivery, never stored)
RAW files get no web copies: galleries show the JPEGs shot alongside them; the RAW goes to Drive.
"""

import asyncio
import io
import uuid
from datetime import datetime

import structlog
from PIL import ExifTags, Image, ImageFilter, ImageOps, ImageStat
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session import session_factory
from app.features.media.models import DriveSync, Photo, PhotoStatus
from app.integrations.storage import get_storage
from app.jobs.queue import enqueue

log = structlog.get_logger(__name__)

THUMB_EDGE = 400
DISPLAY_EDGE = 2048
# Web-copy quality: lowered from 72/82 to cut R2 storage (cost); differences are hard to see on a phone
THUMB_QUALITY = 65
DISPLAY_QUALITY = 75
Image.MAX_IMAGE_PIXELS = 200_000_000  # big enough for 100 MP sensors, small enough to stop bombs


def _taken_at(image: Image.Image) -> datetime | None:
    try:
        exif = image.getexif().get_ifd(ExifTags.IFD.Exif)
        raw = exif.get(ExifTags.Base.DateTimeOriginal)
        return datetime.strptime(str(raw), "%Y:%m:%d %H:%M:%S") if raw else None
    except ValueError, KeyError, AttributeError:
        return None


# Laplacian edge strength at which a photo counts as fully sharp (score 1.0). Set from synthetic
# test patterns only (a crisp line chart scores 1.0, the same blurred about 0.13): we never open
# real wedding photos (CLAUDE.md hard rule 1). Check the spread of scores on a real gallery from
# aggregate numbers before relying on it; it only orders photos, never hides one.
SHARP_AT = 40.0
_LAPLACIAN = ImageFilter.Kernel((3, 3), (0, 1, 0, 1, -4, 1, 0, 1, 0), scale=1, offset=128)


def sharpness(image: Image.Image) -> float:
    """0..1: how much fine detail the photo has (the spread of a Laplacian edge filter).

    Measured on a 1024 px greyscale copy so it is quick and comparable across camera sizes.
    Used only to put sharper frames first in "best first" galleries; it never hides a photo.
    """
    grey = image.convert("L")
    grey.thumbnail((1024, 1024), Image.Resampling.BILINEAR)
    spread = ImageStat.Stat(grey.filter(_LAPLACIAN)).stddev[0]
    return round(min(1.0, spread / SHARP_AT), 3)


def render_copies(data: bytes) -> tuple[bytes, bytes, int, int, datetime | None, float]:
    with Image.open(io.BytesIO(data)) as source:
        taken = _taken_at(source)
        image = ImageOps.exif_transpose(source).convert("RGB")
    width, height = image.size

    def scaled(edge: int) -> Image.Image:
        copy = image.copy()
        copy.thumbnail((edge, edge), Image.Resampling.LANCZOS)
        return copy

    def webp(copy: Image.Image, quality: int) -> bytes:
        out = io.BytesIO()
        # method=6: slowest, smallest WebP. Encoding happens once per photo; storage is paid every month.
        copy.save(out, "WEBP", quality=quality, method=6)
        return out.getvalue()

    display = scaled(DISPLAY_EDGE)

    return (
        webp(scaled(THUMB_EDGE), THUMB_QUALITY),
        webp(display, DISPLAY_QUALITY),
        width,
        height,
        taken,
        sharpness(display),  # from the 2048 px copy, not the full-size original: same score, far cheaper
    )


class OriginalUnavailableError(Exception):
    """Drive didn't hand back the original; the job is retried later."""


def _sharpness_of(data: bytes) -> float:
    with Image.open(io.BytesIO(data)) as image:
        return sharpness(image)


async def _finish_from_browser_copies(photo: Photo) -> bool:
    """A photo sent straight to Drive whose browser already made both web copies: only the
    sharpness score is left, read from the 2048 px copy. False when the copy can't be read."""
    assert photo.display_key is not None
    try:
        data = await get_storage().get(photo.display_key)
        photo.sharpness = await asyncio.to_thread(_sharpness_of, data)
    except OSError, ValueError, Image.DecompressionBombError:
        return False
    return True


async def _original(db: AsyncSession, photo: Photo) -> bytes:
    """The bytes to make web copies from: the original in the studio's Drive."""
    from app.features.media.drive import download_original

    data = await download_original(db, photo)
    if data is None:
        raise OriginalUnavailableError(str(photo.id))
    return data


async def process_photo(photo_id: str) -> None:
    storage = get_storage()
    async with session_factory()() as db:
        photo = await db.scalar(select(Photo).where(Photo.id == uuid.UUID(photo_id)).with_for_update())
        if photo is None or photo.status == PhotoStatus.READY:
            return
        if not photo.drive_file_id:
            return
        browser_copies = not photo.is_raw and photo.thumb_key and photo.display_key
        if browser_copies and not await _finish_from_browser_copies(photo):
            photo.thumb_key = photo.display_key = None  # unreadable: make them from the original
        if not photo.is_raw and not photo.display_key:
            try:
                data = await _original(db, photo)
                # CPU-heavy (seconds for a 24 MP photo): off the event loop so other work keeps moving
                thumb, display, width, height, taken, sharp = await asyncio.to_thread(render_copies, data)
            except (OSError, ValueError, Image.DecompressionBombError) as exc:
                photo.status = PhotoStatus.FAILED
                photo.error = "This image couldn't be read."
                await db.commit()
                log.warning("photo_processing_failed", photo_id=photo_id, error=type(exc).__name__)
                return
            if photo.share_id is not None:
                from app.features.shares.service import web_prefix

                base = web_prefix(photo.studio_id, photo.share_id) + photo.id.hex
            else:
                assert photo.order_id is not None
                base = f"studios/{photo.studio_id}/web/{photo.order_id.hex}/{photo.id.hex}"
            await storage.put(f"{base}/t.webp", thumb, "image/webp")
            await storage.put(f"{base}/d.webp", display, "image/webp")
            photo.thumb_key, photo.display_key = f"{base}/t.webp", f"{base}/d.webp"
            photo.width, photo.height, photo.sharpness = width, height, sharp
            photo.taken_at = photo.taken_at or taken
        elif photo.is_raw:
            photo.faces_status = "skipped"
        shared = photo.share_id is not None
        if shared:
            # A share keeps web copies only: the original stays on the studio's own disk.
            photo.faces_status = "off"
            photo.drive_status = DriveSync.SKIPPED
        elif not photo.is_raw:
            from app.features.gallery.models import Gallery

            ai_on = await db.scalar(select(Gallery.ai_enabled).where(Gallery.order_id == photo.order_id))
            if not ai_on:
                photo.faces_status = "off"  # face matching not turned on for this event
        photo.status = PhotoStatus.READY
        await db.commit()
        faces_needed = photo.faces_status == "pending"
    if shared:
        return
    if faces_needed:
        await enqueue("faces.detect_photo", lock=f"faces:{photo_id}", photo_id=photo_id)
