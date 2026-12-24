"""Hourly maintenance: selection reminders, CRM task reminders and expiry clean-up.

Runs from the worker (Procrastinate periodic task). Each step is idempotent.
"""

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import structlog
from sqlalchemy import select

from app.core.config import get_settings
from app.database.session import session_factory
from app.features.gallery.models import Gallery, Mark, Pick, Selector
from app.features.notifications.service import alert_once, send
from app.features.studios.models import Studio

log = structlog.get_logger(__name__)


# Days to wait after the 1st, 2nd, 3rd… reminder before the next. Each is a paid WhatsApp template,
# so selectors get at most MAX_REMINDERS (on days 0, 2, 6, 13 and 20), not one a day for a year.
REMINDER_GAPS_DAYS = (2, 4, 7, 7)
MAX_REMINDERS = len(REMINDER_GAPS_DAYS) + 1


def _reminder_due(selector: Selector, now: datetime) -> bool:
    if selector.reminders_sent >= MAX_REMINDERS:
        return False
    if selector.last_reminded_at is None or selector.reminders_sent == 0:
        return True
    gap = timedelta(days=REMINDER_GAPS_DAYS[selector.reminders_sent - 1])
    # Four hours' slack so the hourly run inside the 10:00-19:00 window doesn't drift later each time.
    return selector.last_reminded_at <= now - gap + timedelta(hours=4)


async def selection_reminders(now: datetime | None = None) -> int:
    """WhatsApp reminders (10:00-19:00 in the studio's time zone) to selectors who haven't submitted,
    on a tapering schedule."""
    from app.features.subscriptions import entitlements
    from app.features.subscriptions.entitlements import Feature, Limit

    now = now or datetime.now(UTC)
    sent = 0
    room: dict[object, int | None] = {}  # studio id -> automatic messages left this month
    async with session_factory()() as db:
        rows = (
            await db.execute(
                select(Selector, Gallery, Studio)
                .join(Gallery, Gallery.id == Selector.gallery_id)
                .join(Studio, Studio.id == Gallery.studio_id)
                .where(
                    Gallery.published.is_(True),
                    Gallery.selection_enabled.is_(True),
                    Gallery.daily_reminders.is_(True),
                    Gallery.expires_at > now,
                    Selector.submitted_at.is_(None),
                    Selector.phone.is_not(None),
                    Selector.reminders_sent < MAX_REMINDERS,
                )
            )
        ).all()
        for selector, gallery, studio in rows:
            if not 10 <= now.astimezone(ZoneInfo(studio.timezone)).hour < 19:
                continue
            if gallery.selection_deadline and gallery.selection_deadline < now:
                continue
            if not _reminder_due(selector, now):
                continue
            if studio.id not in room:
                room[studio.id] = (
                    await entitlements.monthly_room(
                        db, studio.id, studio.timezone, Limit.WHATSAPP_AUTO_PER_MONTH, now
                    )
                    if await entitlements.has(db, studio.id, Feature.AUTO_SELECTION_REMINDERS)
                    else 0
                )
            left = room[studio.id]
            if left is not None and left <= 0:
                continue  # not in the plan, or this month's automatic messages are used up
            assert selector.phone
            link = f"{get_settings().frontend_url}/g/{gallery.code}?s={selector.token}"
            queued = await send(
                "whatsapp",
                selector.phone,
                "selection_reminder",
                [selector.name, studio.name, link],
                studio_id=studio.id,
            )
            if not queued:
                # WhatsApp is switched off: keep the reminder for later instead of using it up, and
                # tell the studio (once a day per gallery) so it can share the link itself.
                await alert_once(
                    db,
                    studio.id,
                    "reminders_off",
                    f"Selection reminders for {gallery.title} aren't going out",
                    "WhatsApp messages are switched off, so families who haven't finished choosing "
                    "weren't reminded. Share the selection link yourself from the gallery's Sharing step.",
                    link=f"/bookings/{gallery.order_id}?tab=photos",
                )
                continue
            selector.last_reminded_at = now
            selector.reminders_sent += 1
            await entitlements.count(db, studio.id, studio.timezone, Limit.WHATSAPP_AUTO_PER_MONTH, now=now)
            if left is not None:
                room[studio.id] = left - 1
            sent += 1
        await db.commit()
    return sent


async def expire_galleries(now: datetime | None = None) -> int:
    """Expired galleries lose their web copies and faceprints; originals stay in Drive (ADR 0005).
    A gallery the studio unpublished before it expired is purged too: faceprints and guest data
    never outlive the event (DPDP)."""
    from app.features.faces.models import Face, Guest
    from app.features.faces.service import purge_gallery_faces

    now = now or datetime.now(UTC)
    count = 0
    has_faces = select(Face.id).where(Face.order_id == Gallery.order_id).correlate(Gallery).exists()
    has_guests = select(Guest.id).where(Guest.gallery_id == Gallery.id).correlate(Gallery).exists()
    async with session_factory()() as db:
        expired = list(
            await db.scalars(
                select(Gallery).where(
                    Gallery.expires_at < now, Gallery.published.is_(True) | has_faces | has_guests
                )
            )
        )
        for gallery in expired:
            await purge_gallery_faces(db, gallery)
            gallery.published = False
            count += 1
        await db.commit()
    return count


async def expiry_warnings(now: datetime | None = None) -> int:
    """Tells the studio 7 days and 1 day before a live gallery closes and its web copies go."""
    from app.features.notifications.service import notify

    now = now or datetime.now(UTC)
    sent = 0
    async with session_factory()() as db:
        soon = await db.scalars(
            select(Gallery).where(
                Gallery.published.is_(True),
                Gallery.expires_at > now,
                Gallery.expires_at <= now + timedelta(days=7),
            )
        )
        for gallery in soon:
            days = 1 if gallery.expires_at <= now + timedelta(days=1) else 7
            if gallery.expiry_warned is not None and gallery.expiry_warned <= days:
                continue
            when = "tomorrow" if days == 1 else "in a week"
            notify(
                db,
                gallery.studio_id,
                "gallery_expiring",
                f"{gallery.title} closes {when}",
                "Its web copies and guest faceprints will be deleted (originals stay in Drive). "
                "Extend the date in Gallery settings to keep it open.",
                f"/bookings/{gallery.order_id}?tab=gallery",
            )
            gallery.expiry_warned = days
            sent += 1
        await db.commit()
    return sent


async def prune_removed_copies() -> int:
    """After the couple submits, display copies of photos they marked Remove are deleted (cost)."""
    from app.features.media.models import Photo
    from app.integrations.storage import get_storage

    removed = 0
    async with session_factory()() as db:
        rows = (
            (
                await db.execute(
                    select(Photo)
                    .join(Pick, Pick.photo_id == Photo.id)
                    .join(Selector, Selector.id == Pick.selector_id)
                    .where(
                        Selector.is_primary.is_(True),
                        Selector.submitted_at.is_not(None),
                        Pick.mark == Mark.REMOVED,
                        Photo.display_key.is_not(None),
                    )
                    .limit(500)
                )
            )
            .scalars()
            .all()
        )
        storage = get_storage()
        for photo in rows:
            assert photo.display_key
            await storage.delete(photo.display_key)
            photo.display_key = None
            removed += 1
        await db.commit()
    return removed


async def prune_unpicked_copies(now: datetime | None = None) -> int:
    """Family-only galleries drop the 2048 px copies of photos nobody picked (cost).

    Only when no one else views the gallery: it is face-only (PIN viewers see nothing) and Spotlight
    is off. Starts `gallery_trim_after_days` after the couple submits, so a quick reopen loses
    nothing. Kept: thumbnails, every Selected or Important photo (any selector), the cover.
    Originals stay in Drive. Share links have their own photos and are never touched here."""
    from app.features.gallery.models import Visibility
    from app.features.media.models import Photo
    from app.integrations.storage import get_storage

    cutoff = (now or datetime.now(UTC)) - timedelta(days=get_settings().gallery_trim_after_days)
    picked = (
        select(Pick.photo_id)
        .join(Selector, Selector.id == Pick.selector_id)
        .where(Selector.gallery_id == Gallery.id, Pick.mark.in_([Mark.SELECTED, Mark.IMPORTANT]))
    )
    submitted = select(Selector.id).where(
        Selector.gallery_id == Gallery.id,
        Selector.is_primary.is_(True),
        Selector.submitted_at.is_not(None),
        Selector.submitted_at <= cutoff,
    )
    removed = 0
    async with session_factory()() as db:
        rows = (
            await db.scalars(
                select(Photo)
                .join(Gallery, Gallery.order_id == Photo.order_id)
                .where(
                    Gallery.ai_enabled.is_(False),
                    Gallery.visibility == Visibility.FACE_ONLY,
                    submitted.exists(),
                    Photo.display_key.is_not(None),
                    Photo.id.not_in(picked),
                    (Gallery.cover_photo_id.is_(None)) | (Gallery.cover_photo_id != Photo.id),
                )
                .limit(1000)
            )
        ).all()
        storage = get_storage()
        for photo in rows:
            assert photo.display_key
            await storage.delete(photo.display_key)
            photo.display_key = None
            removed += 1
        await db.commit()
    return removed


async def abandoned_uploads(now: datetime | None = None) -> int:
    """Uploads never finished within the resume window (a Drive session lasts about a week): the
    hidden photo rows and any web copies go. Google drops the unused Drive session by itself."""
    from app.features.media.models import Photo, PhotoStatus
    from app.integrations.storage import get_storage

    window = get_settings().upload_resume_seconds
    cutoff = (now or datetime.now(UTC)) - timedelta(seconds=window)
    storage = get_storage()
    async with session_factory()() as db:
        rows = (
            await db.scalars(
                select(Photo)
                .where(Photo.status == PhotoStatus.UPLOADING, Photo.created_at < cutoff)
                .limit(1000)
            )
        ).all()
        for photo in rows:
            for key in (photo.thumb_key, photo.display_key):
                if key:
                    await storage.delete(key)
            if photo.order_id is not None and photo.share_id is None and not photo.is_raw:
                # web copies the browser put before giving up (not recorded on the row until complete)
                base = f"studios/{photo.studio_id}/web/{photo.order_id.hex}/{photo.id.hex}"
                for name in ("t.webp", "d.webp"):
                    await storage.delete(f"{base}/{name}")
            await db.delete(photo)
        await db.commit()
    return len(rows)


async def _gst_reminders() -> int:
    from app.features.reports.gst_report import monthly_reminders

    async with session_factory()() as db:
        return await monthly_reminders(db)


async def _quote_expiry_reminders() -> int:
    from app.features.billing.documents import expiry_reminders

    async with session_factory()() as db:
        return await expiry_reminders(db)


async def run_hourly() -> None:
    from app.features.bookings.reminders import booking_detail_reminders
    from app.features.crm.service import task_reminders
    from app.features.faces.guests import send_ready_emails
    from app.features.faces.service import retry_waiting_faces
    from app.features.gallery.drive_links import close_expired as close_drive_links
    from app.features.gallery.exports import selected_copies_upkeep
    from app.features.gallery.zips import delete_old_zips
    from app.features.search.retrieval import refresh_vectors
    from app.features.shares.service import expire_shares

    async with session_factory()() as db:
        ready_emails = await send_ready_emails(db)

    results = {
        "face_ready_emails": ready_emails,
        "selection_reminders": await selection_reminders(),
        "task_reminders": await task_reminders(),
        "booking_detail_reminders": await booking_detail_reminders(),
        "expiry_warnings": await expiry_warnings(),
        "expired_galleries": await expire_galleries(),
        "expired_shares": await expire_shares(),
        "pruned_copies": await prune_removed_copies(),
        "trimmed_copies": await prune_unpicked_copies(),
        "old_zips": await delete_old_zips(),
        "closed_drive_links": await close_drive_links(),
        **{f"selected_copies_{k}": v for k, v in (await selected_copies_upkeep()).items()},
        "abandoned_uploads": await abandoned_uploads(),
        "faces_retried": await retry_waiting_faces(),
        "gst_reminders": await _gst_reminders(),
        "quote_expiry_reminders": await _quote_expiry_reminders(),
    }
    try:
        from app.features.billing.reminders import run as payment_reminders

        for key, value in (await payment_reminders()).items():
            results[f"payment_reminders_{key}"] = value
    except Exception:
        log.exception("payment_reminders_failed")
    try:
        async with session_factory()() as db:
            results["search_vectors"] = await refresh_vectors(db)
    except Exception:
        log.exception("search_vector_refresh_failed")
    log.info("hourly_maintenance", **results)
