"""The couple's originals, straight from the studio's Google Drive (never through our servers).

Everything stays in the studio's own Drive (`drive.file` scope); the couple only ever gets
read-only "anyone with the link" access, handed out after the gallery's PIN and their own link:

- `all`: each visible function folder of the booking is shared as it is (no copies).
- `picks` / `favourites`: the photos they marked for the album, or their hearts, are copied inside
  the studio's Drive into one dated folder per Google account, which is shared. The copies use the
  studio's storage, so they go to the Drive bin after `drive_copy_days`.
- `file`: one original, shared for a single download.

Every link closes (copies binned, sharing switched off) when it expires or the gallery does.
Google zips big folders into parts of about 2 GB, may pause a file that is downloaded too often,
and anyone a link is forwarded to can use it until it closes: the studio is told each of these.
"""

import hashlib
import uuid
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

import structlog
from fastapi import Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import ForbiddenError, UnprocessableError
from app.database.session import session_factory
from app.features.bookings.models import Order
from app.features.gallery import growth, schemas
from app.features.gallery.models import (
    DownloadSize,
    Favourite,
    Gallery,
    GalleryDriveLink,
    Mark,
    Pick,
    Selector,
)
from app.features.media.drive import connection_by_id, drive_for, ensure_folder
from app.features.media.models import DriveFolder, Folder, Photo, PhotoStatus
from app.features.notifications.service import alert_once
from app.integrations import google_drive

log = structlog.get_logger(__name__)

Scope = Literal["all", "picks", "favourites"]
LABELS = {"picks": "Album picks", "favourites": "Favourites"}
STALE_PREPARING = timedelta(hours=2)  # a job that never finished: let the couple ask again


def folder_url(folder_id: str) -> str:
    return f"https://drive.google.com/drive/folders/{folder_id}"


def _now() -> datetime:
    return datetime.now(UTC)


def originals_allowed(gallery: Gallery) -> bool:
    return gallery.client_downloads and DownloadSize.ORIGINAL in growth.family_sizes(gallery)


def _visible(gallery: Gallery) -> Any:
    """Conditions for the booking's photos the family can see (ready, not in a hidden folder)."""
    return (
        Photo.order_id == gallery.order_id,
        Photo.status == PhotoStatus.READY,
        Folder.hidden.is_(False),
    )


async def scope_photo_ids(
    db: AsyncSession, gallery: Gallery, selector_id: uuid.UUID, scope: str
) -> list[uuid.UUID]:
    """The selector's own album picks (Selected or Important), or their favourites, in album order."""
    query = select(Photo.id).join(Folder, Folder.id == Photo.folder_id).where(*_visible(gallery))
    if scope == "picks":
        query = query.join(Pick, (Pick.photo_id == Photo.id) & (Pick.selector_id == selector_id)).where(
            Pick.mark.in_([Mark.SELECTED, Mark.IMPORTANT])
        )
    else:
        query = query.join(
            Favourite, (Favourite.photo_id == Photo.id) & (Favourite.selector_id == selector_id)
        )
    return list(await db.scalars(query.order_by(Folder.position, Photo.position)))


def _digest(ids: list[uuid.UUID]) -> str:
    return hashlib.sha256("|".join(map(str, ids)).encode()).hexdigest()


def link_out(row: GalleryDriveLink) -> schemas.DriveLinkOut:
    ready = row.status == "ready"
    return schemas.DriveLinkOut(
        status="ready" if ready else "preparing" if row.status == "preparing" else "failed",
        links=[schemas.DriveLinkItem(label=link["label"], url=link["url"]) for link in row.links]
        if ready
        else [],
        photo_count=row.photo_count,
        skipped=row.skipped,
        expires_at=row.expires_at,
        error=row.error,
    )


async def request_link(db: AsyncSession, code: str, request: Request, scope: Scope) -> schemas.DriveLinkOut:
    """Get-or-create the couple's Drive link for a scope; ask again while it is "preparing"."""
    from app.features.gallery.public import _require_access, load
    from app.jobs.queue import enqueue

    access = await load(db, code, request)
    _require_access(access)
    if access.selector is None:
        raise ForbiddenError("Only the couple and family can download originals.", code="view_only")
    gallery, selector = access.gallery, access.selector
    if not originals_allowed(gallery):
        raise ForbiddenError("Original photos aren't offered for this gallery.", code="originals_off")
    settings = get_settings()
    now = _now()
    ids: list[uuid.UUID] = []
    digest, owner = "all", None
    if scope != "all":
        ids = await scope_photo_ids(db, gallery, selector.id, scope)
        if not ids:
            what = "marked any photos for the album" if scope == "picks" else "added any favourites"
            raise UnprocessableError(f"You haven't {what} yet.", code="nothing_to_download")
        if len(ids) > settings.drive_copy_max_photos:
            raise UnprocessableError(
                f"Download up to {settings.drive_copy_max_photos} originals at a time.",
                code="too_many_originals",
            )
        digest, owner = _digest(ids), selector.id
    existing = await db.scalar(
        select(GalleryDriveLink)
        .where(
            GalleryDriveLink.gallery_id == gallery.id,
            GalleryDriveLink.scope == scope,
            GalleryDriveLink.digest == digest,
            GalleryDriveLink.selector_id.is_(None)
            if owner is None
            else GalleryDriveLink.selector_id == owner,
            (GalleryDriveLink.status == "ready")
            | (
                (GalleryDriveLink.status == "preparing")
                & (GalleryDriveLink.created_at > now - STALE_PREPARING)
            ),
            GalleryDriveLink.expires_at.is_(None) | (GalleryDriveLink.expires_at > now + timedelta(hours=1)),
        )
        .order_by(GalleryDriveLink.created_at.desc())
        .limit(1)
    )
    if existing is not None:
        return link_out(existing)
    if scope != "all":
        made_today = await db.scalar(
            select(func.count())
            .select_from(GalleryDriveLink)
            .where(
                GalleryDriveLink.selector_id == selector.id,
                GalleryDriveLink.scope.in_(["picks", "favourites"]),
                GalleryDriveLink.created_at > now - timedelta(days=1),
            )
        )
        if int(made_today or 0) >= settings.drive_copy_sets_per_day:
            raise UnprocessableError(
                "You've made several download folders today. Use the latest one, or try again tomorrow.",
                code="drive_links_limit",
            )
    row = GalleryDriveLink(
        studio_id=gallery.studio_id,
        gallery_id=gallery.id,
        selector_id=owner,
        scope=scope,
        digest=digest,
        status="preparing",
        links=[],
        photo_count=len(ids),
        expires_at=None
        if scope == "all"
        else min(now + timedelta(days=settings.drive_copy_days), gallery.expires_at),
    )
    db.add(row)
    await db.commit()
    await enqueue("gallery.drive_links", lock=f"drive-link:{row.id}", link_id=str(row.id))
    await db.refresh(row)  # eager mode (dev, tests) has already prepared it
    return link_out(row)


def _entry(label: str, url: str, drive_id: str, connection_id: uuid.UUID, *, copied: bool) -> dict[str, Any]:
    return {
        "label": label,
        "url": url,
        "drive_id": drive_id,
        "connection_id": str(connection_id),
        "copied": copied,
    }


async def original_url(db: AsyncSession, gallery: Gallery, photo: Photo) -> str | None:
    """A one-photo original download that never passes through our servers: the studio's Drive
    file shared read-only. None when the photo has no Drive file."""

    if photo.drive_file_id:
        shared = await db.scalar(
            select(GalleryDriveLink.id).where(
                GalleryDriveLink.gallery_id == gallery.id,
                GalleryDriveLink.scope == "file",
                GalleryDriveLink.photo_id == photo.id,
                GalleryDriveLink.status == "ready",
            )
        )
        if shared is not None:
            return google_drive.download_link(photo.drive_file_id)
        found = await drive_for(db, gallery.studio_id, photo.drive_connection_id)
        if found is not None:
            conn, token = found
            try:
                async with google_drive.DriveClient(get_settings(), token) as client:
                    await client.share_by_link(photo.drive_file_id)
            except google_drive.ANY_ERROR:
                log.warning("drive_original_share_failed", photo_id=str(photo.id))
            else:
                url = google_drive.download_link(photo.drive_file_id)
                db.add(
                    GalleryDriveLink(
                        studio_id=gallery.studio_id,
                        gallery_id=gallery.id,
                        scope="file",
                        photo_id=photo.id,
                        digest=str(photo.id),
                        status="ready",
                        links=[
                            _entry(photo.original_filename, url, photo.drive_file_id, conn.id, copied=False)
                        ],
                        photo_count=1,
                    )
                )
                await db.commit()
                return url
    return None


# --- the job ---------------------------------------------------------------------------------


async def _share_folders(db: AsyncSession, gallery: Gallery) -> tuple[list[dict[str, Any]], int, int]:
    """`all`: shares each visible function folder's Drive folder, per Google account."""
    rows = (
        await db.execute(
            select(
                Folder.id,
                Folder.name,
                Folder.position,
                Photo.drive_connection_id,
                func.count().filter(Photo.drive_file_id.is_not(None)),
                func.count().filter(Photo.drive_file_id.is_(None)),
            )
            .select_from(Photo)
            .join(Folder, Folder.id == Photo.folder_id)
            .where(*_visible(gallery))
            .group_by(Folder.id, Folder.name, Folder.position, Photo.drive_connection_id)
            .order_by(Folder.position)
        )
    ).all()
    skipped = sum(int(r[5]) for r in rows)
    accounts = {r[3] for r in rows if r[4]}
    links: list[dict[str, Any]] = []
    count = 0
    for folder_id, name, _position, connection_id, in_drive, _missing in rows:
        if not in_drive:
            continue
        found = await drive_for(db, gallery.studio_id, connection_id)
        drive_folder = (
            await db.scalar(
                select(DriveFolder).where(
                    DriveFolder.connection_id == found[0].id, DriveFolder.key == f"folder:{folder_id}"
                )
            )
            if found
            else None
        )
        if found is None or drive_folder is None:
            skipped += int(in_drive)
            continue
        conn, token = found
        async with google_drive.DriveClient(get_settings(), token) as client:
            await client.share_by_link(drive_folder.drive_folder_id)
        label = name if len(accounts) < 2 else f"{name} ({conn.google_email or 'another Drive'})"
        drive_id = drive_folder.drive_folder_id
        links.append(_entry(label, folder_url(drive_id), drive_id, conn.id, copied=False))
        count += int(in_drive)
    return links, count, skipped


async def _copy_set(
    db: AsyncSession, row: GalleryDriveLink, gallery: Gallery, order: Order
) -> tuple[int, int, int]:
    """`picks` / `favourites`: copies the originals into a dated folder per Google account.
    Returns (copied, skipped, bytes copied)."""
    assert row.selector_id is not None
    ids = await scope_photo_ids(db, gallery, row.selector_id, row.scope)
    rank = {pid: i for i, pid in enumerate(ids)}
    photos = sorted(await db.scalars(select(Photo).where(Photo.id.in_(ids))), key=lambda p: rank[p.id])
    by_account: dict[uuid.UUID | None, list[Photo]] = defaultdict(list)
    skipped = 0
    for photo in photos:
        if photo.drive_file_id:
            by_account[photo.drive_connection_id].append(photo)
        else:
            skipped += 1
    selector = await db.get(Selector, row.selector_id)
    name = f"{LABELS[row.scope]} - {selector.name if selector else 'Family'} - {_now():%d %b %Y}"
    copied = size = 0
    for connection_id, items in by_account.items():
        found = await drive_for(db, gallery.studio_id, connection_id)
        if found is None:
            skipped += len(items)
            continue
        conn, token = found
        async with google_drive.DriveClient(get_settings(), token) as client:
            parent = await ensure_folder(db, client, conn, order, None)
            folder_id = await client.create_folder(name, parent)
            # Recorded before copying, so a failure part-way still gets binned by the nightly cleanup.
            label = name if len(by_account) < 2 else f"{name} ({conn.google_email or 'another Drive'})"
            row.links = [*row.links, _entry(label, folder_url(folder_id), folder_id, conn.id, copied=True)]
            await db.commit()
            for photo in items:
                assert photo.drive_file_id
                await client.copy(photo.drive_file_id, parent=folder_id, name=photo.original_filename)
                copied += 1
                size += photo.size_bytes
            await client.share_by_link(folder_id)
    return copied, skipped, size


def gb(size: int) -> str:
    return f"{max(size / 1024**3, 0.1):.1f} GB"


async def _drive_limit_alert(db: AsyncSession, gallery: Gallery, what: str) -> None:
    await alert_once(
        db,
        gallery.studio_id,
        "drive_copy_limit",
        f"Google Drive's daily limit was reached: {gallery.title}",
        f"Google caps how much each Drive account can copy and upload a day (750 GB). {what} "
        "It carries on tomorrow; uploads to Drive wait too.",
        f"/bookings/{gallery.order_id}?tab=gallery&step=picks",
    )


async def prepare(link_id: str) -> None:
    """Job: shares the folders, or copies the picks into a folder and shares it."""
    async with session_factory()() as db:
        row = await db.get(GalleryDriveLink, uuid.UUID(link_id))
        if row is None or row.status != "preparing":
            return
        gallery = await db.get_one(Gallery, row.gallery_id)
        order = await db.get_one(Order, gallery.order_id)
        size = 0
        try:
            if row.scope == "all":
                links, count, skipped = await _share_folders(db, gallery)
                row.links = links
            else:
                count, skipped, size = await _copy_set(db, row, gallery, order)
        except google_drive.DriveQuotaError:
            row.status = "failed"
            row.error = "Google Drive's daily limit was reached. Try again tomorrow."
            await _drive_limit_alert(db, gallery, "The couple's download folder couldn't be made.")
            await db.commit()
            return
        except google_drive.DriveAuthError:
            row.status, row.error = "failed", "The studio's Google Drive needs reconnecting."
            await alert_once(
                db,
                gallery.studio_id,
                "drive_error",
                "Reconnect Google Drive",
                f"The couple of {gallery.title} asked for their originals, but Google Drive needs "
                "reconnecting in Settings.",
                "/settings",
            )
            await db.commit()
            return
        row.photo_count, row.skipped = count, skipped
        if not row.links or not count:
            row.status = "failed"
            row.error = "These photos haven't reached Google Drive yet. Try again later."
            await db.commit()
            return
        row.status = "ready"
        closes = row.expires_at or gallery.expires_at
        if row.scope == "all":
            body = (
                f"The couple can download the originals from your Google Drive until {closes:%d %b %Y}. "
                "Google zips big folders into parts of about 2 GB, so a laptop works best. Anyone the link "
                "is forwarded to can download too, and Google may pause a file that's downloaded too often."
            )
        else:
            body = (
                f"{count} originals were copied into a folder in your Google Drive for the couple. The "
                f"copies use about {gb(size)} of your Drive and go to the Drive bin on {closes:%d %b %Y}. "
                "Anyone the link is forwarded to can download until then."
            )
        await alert_once(
            db,
            gallery.studio_id,
            "drive_links_shared",
            f"Originals shared from your Drive: {gallery.title}",
            body,
            f"/bookings/{gallery.order_id}?tab=gallery&step=picks",
        )
        await db.commit()


async def close_expired(now: datetime | None = None) -> int:
    """Hourly: bins expired copies and switches off sharing that outlived its link, or a gallery that
    expired or was unpublished."""
    now = now or _now()
    closed = 0
    async with session_factory()() as db:
        rows = list(
            await db.scalars(
                select(GalleryDriveLink)
                .join(Gallery, Gallery.id == GalleryDriveLink.gallery_id)
                .where(
                    GalleryDriveLink.status.in_(["preparing", "ready", "failed"]),
                    (GalleryDriveLink.expires_at < now)
                    | (Gallery.expires_at < now)
                    | Gallery.published.is_(False)
                    | (GalleryDriveLink.status == "failed")
                    | (
                        (GalleryDriveLink.status == "preparing")
                        & (GalleryDriveLink.created_at < now - timedelta(days=1))
                    ),
                )
                .limit(500)
            )
        )
        for row in rows:
            for link in row.links:
                found = await connection_by_id(db, uuid.UUID(link["connection_id"]))
                if found is None:
                    continue  # Drive disconnected: Google already cut the app's access
                try:
                    async with google_drive.DriveClient(get_settings(), found[1]) as client:
                        if link.get("copied"):
                            await client.trash(link["drive_id"])
                        else:
                            await client.unshare(link["drive_id"])
                except google_drive.ANY_ERROR:
                    log.warning("drive_link_close_failed", link_id=str(row.id))
            row.status, row.closed_at = "closed", now
            closed += 1
        await db.commit()
    return closed
