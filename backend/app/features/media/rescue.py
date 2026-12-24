"""Finishes uploads Google has but nobody confirmed.

A browser that closes after a photo's last byte never calls "complete", so the photo stays hidden
although the original is whole in the studio's Drive. Hourly, this asks Google about such uploads and
finishes those that arrived (right folder, name and size). Only what Google doesn't have is ever
dropped (`maintenance.abandoned_uploads`), and never while Google couldn't be asked.
"""

import uuid
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Any

import structlog
from sqlalchemy import select

from app.core.config import get_settings
from app.database.session import session_factory
from app.features.media.drive import connection_by_id
from app.features.media.models import DriveFolder, Photo, PhotoStatus
from app.integrations import google_drive

log = structlog.get_logger(__name__)

LEAVE_ALONE = timedelta(hours=1)  # the browser is most likely still busy with it
NAMES_AT_ONCE = 30  # per question to Google


def _due(created_at: datetime, now: datetime, dropped_before: datetime) -> bool:
    """Every hour for the first day, then once a day, and always before it would be dropped."""
    age = now - created_at
    if age < LEAVE_ALONE:
        return False
    return age < timedelta(days=1) or created_at < dropped_before or created_at.hour == now.hour


async def finish_arrived(now: datetime | None = None) -> tuple[int, set[uuid.UUID]]:
    """Returns how many uploads were finished, and those Google couldn't be asked about."""
    now = now or datetime.now(UTC)
    dropped_before = now - timedelta(seconds=get_settings().upload_resume_seconds)
    async with session_factory()() as db:
        rows = (
            await db.execute(
                select(Photo.id, Photo.created_at, Photo.drive_connection_id, Photo.folder_id, Photo.share_id)
                .where(Photo.status == PhotoStatus.UPLOADING, Photo.created_at < now - LEAVE_ALONE)
                .order_by(Photo.created_at)
                .limit(2000)
            )
        ).all()
    groups: dict[tuple[uuid.UUID | None, str], list[uuid.UUID]] = defaultdict(list)
    for photo_id, created_at, connection_id, folder_id, share_id in rows:
        if _due(created_at, now, dropped_before):
            key = f"share:{share_id}" if share_id else f"folder:{folder_id}"
            groups[connection_id, key].append(photo_id)
    finished = 0
    unanswered: set[uuid.UUID] = set()
    for (connection_id, key), photo_ids in groups.items():
        for at in range(0, len(photo_ids), NAMES_AT_ONCE):
            some = photo_ids[at : at + NAMES_AT_ONCE]
            try:
                finished += await _finish(connection_id, key, some)
            except (
                google_drive.DriveAuthError,
                google_drive.DriveQuotaError,
                google_drive.DriveTransientError,
            ) as exc:
                log.warning("upload_rescue_unanswered", photos=len(some), error=type(exc).__name__)
                unanswered.update(some)
            except Exception:
                log.exception("upload_rescue_failed", photos=len(some))  # one folder never stops the rest
                unanswered.update(some)
    return finished, unanswered


async def _finish(connection_id: uuid.UUID | None, key: str, photo_ids: list[uuid.UUID]) -> int:
    async with session_factory()() as db:
        parent = await db.scalar(
            select(DriveFolder.drive_folder_id).where(
                DriveFolder.connection_id == connection_id, DriveFolder.key == key
            )
        )
        if parent is None:
            return 0  # its folder was never made or is gone: nothing can have arrived there
        found = await connection_by_id(db, connection_id)
        if found is None:
            raise google_drive.DriveAuthError("disconnected")
        photos = list(await db.scalars(select(Photo).where(Photo.id.in_(photo_ids))))
        async with google_drive.DriveClient(get_settings(), found[1]) as client:
            files = await client.find_files(parent, sorted({p.original_filename for p in photos}))
        by_file: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
        for meta in files:
            by_file[str(meta.get("name")), str(meta.get("size"))].append(meta)
        finished = 0
        for photo_id in photo_ids:
            photo = await db.scalar(
                select(Photo)
                .where(Photo.id == photo_id, Photo.status == PhotoStatus.UPLOADING)
                .with_for_update(skip_locked=True)
                .execution_options(populate_existing=True)
            )
            if photo is None:
                await db.rollback()
                continue
            # The same file sent again since then: the studio already has it, don't show it twice.
            again = await db.scalar(
                select(Photo.id)
                .where(
                    Photo.folder_id == photo.folder_id,
                    Photo.original_filename == photo.original_filename,
                    Photo.size_bytes == photo.size_bytes,
                    Photo.status != PhotoStatus.UPLOADING,
                )
                .limit(1)
            )
            arrived = by_file.get((photo.original_filename, str(photo.size_bytes)))
            if again is not None or not arrived:
                await db.rollback()
                continue
            await _confirm(db, photo, arrived[0])
            finished += 1
        return finished


async def _confirm(db: Any, photo: Photo, meta: dict[str, Any]) -> None:
    from app.features.media import uploads
    from app.features.shares import service as shares

    if photo.share_id is not None:
        await shares.finish_upload(db, photo, str(meta["id"]))
    else:
        await uploads.finish_upload(db, photo, str(meta["id"]), meta)
    log.info("upload_rescued", photo_id=str(photo.id))
