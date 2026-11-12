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
from app.features.notifications.service import send
from app.features.studios.models import Studio

log = structlog.get_logger(__name__)
IST = ZoneInfo("Asia/Kolkata")


async def selection_reminders(now: datetime | None = None) -> int:
    """Daily WhatsApp reminder (between 10:00 and 19:00 IST) to selectors who haven't submitted."""
    now = now or datetime.now(UTC)
    local = now.astimezone(IST)
    if not 10 <= local.hour < 19:
        return 0
    sent = 0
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
                )
            )
        ).all()
        for selector, gallery, studio in rows:
            if gallery.selection_deadline and gallery.selection_deadline < now:
                continue
            if selector.last_reminded_at and selector.last_reminded_at > now - timedelta(hours=20):
                continue
            assert selector.phone
            link = f"{get_settings().frontend_url}/g/{gallery.code}?s={selector.token}"
            await send(
                "whatsapp",
                selector.phone,
                "selection_reminder",
                [selector.name, studio.name, link],
                studio_id=studio.id,
            )
            selector.last_reminded_at = now
            sent += 1
        await db.commit()
    return sent


async def expire_galleries(now: datetime | None = None) -> int:
    """Expired galleries lose their web copies and faceprints; originals stay in Drive (ADR 0005)."""
    from app.features.faces.service import purge_gallery_faces

    now = now or datetime.now(UTC)
    count = 0
    async with session_factory()() as db:
        expired = list(
            await db.scalars(select(Gallery).where(Gallery.expires_at < now, Gallery.published.is_(True)))
        )
        for gallery in expired:
            await purge_gallery_faces(db, gallery)
            gallery.published = False
            count += 1
        await db.commit()
    return count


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


async def run_hourly() -> None:
    from app.features.crm.service import task_reminders
    from app.features.gallery.zips import delete_old_zips

    results = {
        "selection_reminders": await selection_reminders(),
        "task_reminders": await task_reminders(),
        "expired_galleries": await expire_galleries(),
        "pruned_copies": await prune_removed_copies(),
        "old_zips": await delete_old_zips(),
    }
    log.info("hourly_maintenance", **results)
