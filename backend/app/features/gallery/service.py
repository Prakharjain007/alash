"""Studio side of galleries: settings, selectors and their links, progress, merged picks,
the selection report (PDF) and the one-click export of selected originals to Drive."""

import asyncio
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from io import BytesIO

from sqlalchemy import distinct, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import security
from app.core.config import get_settings
from app.core.errors import ConflictError, NotFoundError, UnprocessableError
from app.core.permissions import Capability
from app.features.audit import service as audit
from app.features.bookings.models import Order
from app.features.clients.models import Client
from app.features.faces.models import Guest, GuestMatch
from app.features.gallery import growth, schemas
from app.features.gallery.images import image_url
from app.features.gallery.models import Gallery, GalleryView, Pick, Selector
from app.features.media.models import Folder, Photo, PhotoStatus
from app.features.media.service import ensure_function_folders
from app.features.studios.dependencies import StudioContext
from app.features.studios.models import Studio
from app.jobs.queue import enqueue

_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O or 1/I


def _now() -> datetime:
    return datetime.now(UTC)


def _new_code() -> str:
    return "".join(secrets.choice(_CODE_ALPHABET) for _ in range(8))


async def _unique(db: AsyncSession, column: object, make: object) -> str:
    for _ in range(20):
        value = make()  # type: ignore[operator]
        if not await db.scalar(select(Gallery.id).where(column == value)):
            return str(value)
    raise RuntimeError("could not allocate a unique code")


def selector_link(gallery: Gallery, selector: Selector) -> str:
    return f"{get_settings().frontend_url}/g/{gallery.code}?s={selector.token}"


def defaults_of(stored: dict[str, object] | None) -> schemas.GalleryDefaults:
    """The studio's saved gallery defaults; anything missing or no longer valid falls back to built-in."""
    base = schemas.GalleryDefaults().model_dump()
    for key, value in (stored or {}).items():
        if key in base:
            try:
                base = schemas.GalleryDefaults(**{**base, key: value}).model_dump()
            except ValueError:
                continue
    return schemas.GalleryDefaults(**base)


async def get_defaults(ctx: StudioContext) -> schemas.GalleryDefaults:
    ctx.require(Capability.MEDIA_MANAGE)
    return defaults_of(ctx.studio.gallery_defaults)


async def set_defaults(
    db: AsyncSession, ctx: StudioContext, data: schemas.GalleryDefaults
) -> schemas.GalleryDefaults:
    ctx.require(Capability.STUDIO_MANAGE)
    ctx.studio.gallery_defaults = data.model_dump(mode="json")
    audit.record(
        db,
        "studio.gallery_defaults_updated",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="studio",
        entity_id=ctx.studio_id,
    )
    await db.commit()
    return data


async def get_or_create(db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID) -> Gallery:
    ctx.require(Capability.MEDIA_MANAGE)
    order = await db.scalar(select(Order).where(Order.id == order_id, Order.studio_id == ctx.studio_id))
    if order is None:
        raise NotFoundError("Booking not found.")
    gallery = await db.scalar(select(Gallery).where(Gallery.order_id == order.id))
    if gallery is None:
        # The booking page loads several panels at once: lock the booking so only one creates it.
        await db.execute(select(Order.id).where(Order.id == order.id).with_for_update())
        gallery = await db.scalar(select(Gallery).where(Gallery.order_id == order.id))
    if gallery is None:
        d = defaults_of(ctx.studio.gallery_defaults)
        now = _now()
        gallery = Gallery(
            studio_id=ctx.studio_id,
            order_id=order.id,
            title=order.title,
            theme=d.theme,
            access_mode=d.access_mode,
            visibility=d.visibility,
            watermark=d.watermark,
            client_downloads=d.client_downloads,
            guest_downloads=d.guest_downloads,
            screenshot_protection=d.screenshot_protection,
            best_first=d.best_first,
            selection_enabled=d.selection_enabled,
            selection_marks=d.selection_marks,
            daily_reminders=d.daily_reminders,
            pick_limit=d.pick_limit,
            instagram_step=d.instagram_step,
            guest_details=d.guest_details.model_dump(mode="json"),
            guest_download_size=d.guest_download_size,
            client_download_size=d.client_download_size,
            selection_deadline=now + timedelta(days=d.selection_days) if d.selection_days else None,
            code=await _unique(db, Gallery.code, _new_code),
            album_id=_new_code(),
            guest_code=await _unique(
                db, Gallery.guest_code, lambda: f"{secrets.randbelow(900_000) + 100_000}"
            ),
            expires_at=now + timedelta(days=d.validity_days),
            export_state={},
        )
        db.add(gallery)
        await db.flush()
        client = await db.get_one(Client, order.client_id)
        db.add(
            Selector(
                gallery_id=gallery.id,
                name=client.full_name,
                phone=order.couple_phone or client.phone,
                is_primary=True,
                can_see_others=True,
                token=secrets.token_urlsafe(24),
                color="#1b2340",
            )
        )
        await ensure_function_folders(db, order)
        await db.commit()
    return gallery


async def _counts(db: AsyncSession, selector_ids: list[uuid.UUID]) -> dict[tuple[uuid.UUID, str], int]:
    if not selector_ids:
        return {}
    rows = await db.execute(
        select(Pick.selector_id, Pick.mark, func.count())
        .where(Pick.selector_id.in_(selector_ids), Pick.mark.is_not(None))
        .group_by(Pick.selector_id, Pick.mark)
    )
    return {(sid, str(mark)): int(n) for sid, mark, n in rows}


async def guest_search_stats(db: AsyncSession, gallery: Gallery) -> schemas.GuestSearchStats:
    from app.features.faces.service import GUEST_PHOTO_FILTER

    indexed = await db.scalar(
        select(func.count(Photo.id))
        .join(Folder, Folder.id == Photo.folder_id)
        .where(Photo.order_id == gallery.order_id, Photo.faces_status == "done", *GUEST_PHOTO_FILTER)
    )
    searched = await db.scalar(
        select(func.count(Guest.id)).where(Guest.gallery_id == gallery.id, Guest.last_match_at.is_not(None))
    )
    matched = await db.scalar(
        select(func.count(distinct(GuestMatch.guest_id)))
        .join(Guest, Guest.id == GuestMatch.guest_id)
        .join(Photo, Photo.id == GuestMatch.photo_id)
        .join(Folder, Folder.id == Photo.folder_id)
        .where(
            Guest.gallery_id == gallery.id,
            Photo.order_id == gallery.order_id,
            GuestMatch.rejected.is_(False),
            (GuestMatch.tier == "sure") | GuestMatch.confirmed.is_(True),
            *GUEST_PHOTO_FILTER,
        )
    )
    return schemas.GuestSearchStats(
        photos_indexed=int(indexed or 0),
        guests_searched=int(searched or 0),
        guests_matched=int(matched or 0),
    )


async def gallery_out(db: AsyncSession, gallery: Gallery) -> schemas.GalleryOut:
    selectors = list(
        await db.scalars(
            select(Selector)
            .where(Selector.gallery_id == gallery.id)
            .order_by(Selector.is_primary.desc(), Selector.created_at)
        )
    )
    counts = await _counts(db, [s.id for s in selectors])
    photo_count = await db.scalar(
        select(func.count())
        .select_from(Photo)
        .where(Photo.order_id == gallery.order_id, Photo.status == PhotoStatus.READY)
    )
    views = dict(
        (
            await db.execute(
                select(GalleryView.kind, func.coalesce(func.sum(GalleryView.count), 0))
                .where(GalleryView.gallery_id == gallery.id)
                .group_by(GalleryView.kind)
            )
        ).all()
    )
    frontend = get_settings().frontend_url
    studio = await db.get_one(Studio, gallery.studio_id)
    roots = (gallery.export_state or {}).get("roots", {})
    from app.features.gallery.exports import delete_on, export_size

    return schemas.GalleryOut(
        drive_export_urls=[f"https://drive.google.com/drive/folders/{fid}" for fid in roots.values()],
        drive_export_delete_on=delete_on(gallery),
        drive_export_gb=round(export_size(gallery) / 1024**3, 1) if roots else None,
        id=gallery.id,
        order_id=gallery.order_id,
        code=gallery.code,
        album_id=gallery.album_id,
        guest_code=gallery.guest_code,
        title=gallery.title,
        published=gallery.published,
        theme=gallery.theme,
        access_mode=gallery.access_mode,
        pin_set=gallery.pin_hash is not None,
        visibility=gallery.visibility,
        cover_photo_id=gallery.cover_photo_id,
        watermark=gallery.watermark,
        guest_downloads=gallery.guest_downloads,
        client_downloads=gallery.client_downloads,
        selection_enabled=gallery.selection_enabled,
        selection_marks=gallery.selection_marks,
        pick_limit=gallery.pick_limit,
        selection_deadline=gallery.selection_deadline,
        screenshot_protection=gallery.screenshot_protection,
        daily_reminders=gallery.daily_reminders,
        expires_at=gallery.expires_at,
        instagram_url=gallery.instagram_url,
        ai_enabled=gallery.ai_enabled,
        guest_search=await guest_search_stats(db, gallery) if gallery.ai_enabled else None,
        best_first=gallery.best_first,
        uploads_locked=gallery.uploads_locked,
        on_studio_qr=gallery.on_studio_qr,
        instagram_step=gallery.instagram_step,
        studio_instagram=studio.instagram or studio.facebook,
        guest_details=growth.guest_details(gallery),
        guest_download_size="social" if gallery.guest_download_size == "social" else "web",
        client_download_size="web" if gallery.client_download_size == "web" else "original",
        view_link=f"{frontend}/g/{gallery.code}",
        guest_link=f"{frontend}/guest/{gallery.guest_code}",
        photo_count=int(photo_count or 0),
        views=int(views.get("view", 0)),
        downloads=int(views.get("download", 0)),
        selectors=[
            schemas.SelectorOut(
                id=s.id,
                name=s.name,
                phone=s.phone,
                is_primary=s.is_primary,
                pick_limit=s.pick_limit,
                can_see_others=s.can_see_others,
                color=s.color,
                link=selector_link(gallery, s),
                last_seen_at=s.last_seen_at,
                submitted_at=s.submitted_at,
                selected=counts.get((s.id, "selected"), 0),
                important=counts.get((s.id, "important"), 0),
                removed=counts.get((s.id, "removed"), 0),
            )
            for s in selectors
        ],
    )


async def get_gallery(db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID) -> schemas.GalleryOut:
    return await gallery_out(db, await get_or_create(db, ctx, order_id))


async def update_gallery(
    db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID, data: schemas.GallerySettingsIn
) -> schemas.GalleryOut:
    gallery = await get_or_create(db, ctx, order_id)
    changes = data.model_dump(
        exclude_unset=True,
        mode="json",
        exclude={"pin", "clear_pick_limit", "clear_deadline", "ai_enabled"},
    )
    from app.features.subscriptions import service as plans

    publishing = bool(data.published) and not gallery.published
    if publishing:
        await plans.check_event_limit(db, ctx.studio, gallery)
    turn_on_ai = bool(data.ai_enabled) and not gallery.ai_enabled
    if turn_on_ai:
        await plans.enable_ai(db, ctx.studio, gallery)
    if data.instagram_step and not growth.instagram_handle(ctx.studio.instagram or ""):
        raise UnprocessableError(
            "Add your Instagram link in Settings, Studio details first.", code="instagram_missing"
        )
    if data.cover_photo_id and not await db.scalar(
        select(Photo.id).where(Photo.id == data.cover_photo_id, Photo.order_id == gallery.order_id)
    ):
        raise UnprocessableError("Choose a cover from this booking's photos.", code="invalid_cover")
    if (data.pin and gallery.pin_hash) or (
        data.access_mode is not None and data.access_mode != gallery.access_mode
    ):
        gallery.access_version += 1  # everyone who opened it with the old PIN/mode asks again
    for field, value in changes.items():
        if value is not None:
            setattr(
                gallery,
                field,
                data.__dict__[field] if field in ("selection_deadline", "expires_at") else value,
            )
    if gallery.published and (publishing or data.expires_at is not None):
        # The plan sets how long a published gallery stays live (gallery_days).
        limit = await plans.gallery_expiry_limit(db, ctx.studio)
        if data.expires_at is not None and gallery.expires_at > limit + timedelta(days=1):
            raise UnprocessableError(
                f"Your plan keeps galleries live until {limit:%d %b %Y}. Choose an earlier date or upgrade.",
                code="plan_limit",
            )
        gallery.expires_at = min(gallery.expires_at, limit)
    if data.expires_at is not None:
        gallery.expiry_warned = None  # a new closing date gets fresh warnings
    if data.pin:
        gallery.pin_hash = security.hash_password(data.pin)
    if data.clear_pick_limit:
        gallery.pick_limit = None
    if data.clear_deadline:
        gallery.selection_deadline = None
    if gallery.published and gallery.access_mode == "pin" and not gallery.pin_hash:
        raise UnprocessableError(
            "Set a PIN before publishing, or use album ID and date.", code="pin_required"
        )
    audit.record(
        db,
        "gallery.updated",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="gallery",
        entity_id=gallery.id,
        data={"fields": sorted(changes)},
    )
    await db.commit()
    if turn_on_ai:
        # Photos uploaded before face matching was on get their faceprints now.
        pending = await db.scalars(
            select(Photo.id).where(Photo.order_id == gallery.order_id, Photo.faces_status == "off")
        )
        for pid in pending:
            await enqueue("faces.detect_photo", lock=f"faces:{pid}", photo_id=str(pid))
    return await gallery_out(db, gallery)


async def _selector(db: AsyncSession, gallery: Gallery, selector_id: uuid.UUID) -> Selector:
    selector = await db.scalar(
        select(Selector).where(Selector.id == selector_id, Selector.gallery_id == gallery.id)
    )
    if selector is None:
        raise NotFoundError("Selector not found.")
    return selector


async def add_selector(
    db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID, data: schemas.SelectorIn
) -> schemas.GalleryOut:
    gallery = await get_or_create(db, ctx, order_id)
    count = await db.scalar(
        select(func.count()).select_from(Selector).where(Selector.gallery_id == gallery.id)
    )
    if (count or 0) >= 20:
        raise ConflictError("A gallery can have up to 20 selectors.", code="too_many_selectors")
    db.add(Selector(gallery_id=gallery.id, token=secrets.token_urlsafe(24), **data.model_dump()))
    await db.commit()
    return await gallery_out(db, gallery)


async def update_selector(
    db: AsyncSession,
    ctx: StudioContext,
    order_id: uuid.UUID,
    selector_id: uuid.UUID,
    data: schemas.SelectorIn,
    reopen: bool = False,
) -> schemas.GalleryOut:
    gallery = await get_or_create(db, ctx, order_id)
    selector = await _selector(db, gallery, selector_id)
    for field, value in data.model_dump().items():
        setattr(selector, field, value)
    if reopen:
        selector.submitted_at = None
    await db.commit()
    return await gallery_out(db, gallery)


async def remove_selector(
    db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID, selector_id: uuid.UUID
) -> schemas.GalleryOut:
    gallery = await get_or_create(db, ctx, order_id)
    selector = await _selector(db, gallery, selector_id)
    if selector.is_primary:
        raise ConflictError("The couple's link can't be removed.", code="primary_selector")
    await db.delete(selector)
    await db.commit()
    return await gallery_out(db, gallery)


async def reset_selector_link(
    db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID, selector_id: uuid.UUID
) -> schemas.GalleryOut:
    gallery = await get_or_create(db, ctx, order_id)
    selector = await _selector(db, gallery, selector_id)
    selector.token = secrets.token_urlsafe(24)  # the old link stops working
    await db.commit()
    return await gallery_out(db, gallery)


STALL_AFTER = timedelta(days=7)


async def stalled_selections(db: AsyncSession, ctx: StudioContext) -> list[schemas.StalledSelection]:
    """Open selections with no new pick for a week, oldest first, for the Today view."""
    ctx.require(Capability.MEDIA_MANAGE)
    now = _now()
    last_pick = (
        select(Pick.selector_id, func.max(Pick.updated_at).label("at"), func.count().label("n"))
        .group_by(Pick.selector_id)
        .subquery()
    )
    # No picks yet: count from when the selector was added (their link was sent then).
    activity = func.coalesce(last_pick.c.at, Selector.created_at)
    rows = await db.execute(
        select(Gallery.order_id, Gallery.title, Selector.name, func.coalesce(last_pick.c.n, 0), activity)
        .join(Selector, Selector.gallery_id == Gallery.id)
        .outerjoin(last_pick, last_pick.c.selector_id == Selector.id)
        .where(
            Gallery.studio_id == ctx.studio_id,
            Gallery.published.is_(True),
            Gallery.selection_enabled.is_(True),
            Gallery.expires_at > now,
            (Gallery.selection_deadline.is_(None)) | (Gallery.selection_deadline > now),
            Selector.submitted_at.is_(None),
            activity < now - STALL_AFTER,
        )
        .order_by(activity)
        .limit(20)
    )
    return [
        schemas.StalledSelection(
            order_id=order_id, gallery_title=title, selector_name=name, picked=int(n), last_activity_at=at
        )
        for order_id, title, name, n, at in rows
    ]


async def merged_picks(
    db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID, only_marked: bool = True
) -> list[schemas.PhotoPicks]:
    gallery = await get_or_create(db, ctx, order_id)
    rows = await db.execute(
        select(Pick, Selector, Photo)
        .join(Selector, Selector.id == Pick.selector_id)
        .join(Photo, Photo.id == Pick.photo_id)
        .where(Selector.gallery_id == gallery.id, Pick.mark.is_not(None) | Pick.comment.is_not(None))
        .order_by(Photo.folder_id, Photo.position)
    )
    merged: dict[uuid.UUID, schemas.PhotoPicks] = {}
    for pick, selector, photo in rows:
        entry = merged.setdefault(
            photo.id,
            schemas.PhotoPicks(
                photo_id=photo.id,
                folder_id=photo.folder_id,
                filename=photo.original_filename,
                thumb_url=image_url(photo.thumb_key),
                picks=[],
            ),
        )
        entry.picks.append(
            schemas.PickSummary(
                selector_id=selector.id,
                selector_name=selector.name,
                color=selector.color,
                mark=pick.mark,
                comment=pick.comment,
            )
        )
    return list(merged.values())


async def report_pdf(db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID) -> tuple[str, bytes]:
    """PDF of each selector's picks by folder, with comments: what the studio edits and prints."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table

    gallery = await get_or_create(db, ctx, order_id)
    picks = await merged_picks(db, ctx, order_id)
    folders = {
        f.id: f.name for f in await db.scalars(select(Folder).where(Folder.order_id == gallery.order_id))
    }
    styles = getSampleStyleSheet()
    story: list[object] = [
        Paragraph(f"Selection report: {gallery.title}", styles["Title"]),
        Paragraph(f"Generated {_now().strftime('%d %b %Y %H:%M')} UTC", styles["Normal"]),
        Spacer(1, 6 * mm),
    ]
    rows: list[list[str]] = [["Folder", "File", "Selector", "Mark", "Comment"]]
    for item in picks:
        for p in item.picks:
            rows.append(
                [
                    folders.get(item.folder_id, ""),
                    item.filename,
                    p.selector_name,
                    (p.mark or "").capitalize(),
                    (p.comment or "")[:80],
                ]
            )
    if len(rows) == 1:
        rows.append(["", "No picks yet", "", "", ""])
    story.append(Table(rows, repeatRows=1, colWidths=[30 * mm, 45 * mm, 35 * mm, 22 * mm, 48 * mm]))
    buffer = BytesIO()
    await asyncio.to_thread(SimpleDocTemplate(buffer, pagesize=A4, title="Selection report").build, story)
    return f"selection-{gallery.code}.pdf", buffer.getvalue()


async def export_to_drive(db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID) -> schemas.ExportOut:
    """Queues the Drive export of the selection (Important, Selected and With comments folders)."""
    from app.features.gallery.exports import picked_photos

    gallery = await get_or_create(db, ctx, order_id)
    picked = await picked_photos(db, gallery.id)
    ready = [item for item in picked.values() if item.photo.drive_file_id]
    skipped = len(picked) - len(ready)
    if ready or (gallery.export_state or {}).get("copies"):
        # also runs with nothing ready, so photos unmarked since the last export are removed
        await enqueue("selection.export_to_drive", lock=f"export:{gallery.id}", gallery_id=str(gallery.id))
    audit.record(
        db,
        "gallery.exported",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="gallery",
        entity_id=gallery.id,
        data={"photos": len(ready)},
    )
    await db.commit()
    return schemas.ExportOut(queued=len(ready), skipped_not_in_drive=skipped)


async def cleanup_export(
    db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID
) -> schemas.ExportCleanupOut:
    """ "I've downloaded it": the selection's Selected copies go to the studio's Drive bin now
    (the originals in the function folders are untouched)."""
    ctx.require(Capability.MEDIA_MANAGE)
    gallery = await get_or_create(db, ctx, order_id)
    roots = (gallery.export_state or {}).get("roots", {})
    if roots:
        await enqueue(
            "selection.cleanup_export", lock=f"export-cleanup:{gallery.id}", gallery_id=str(gallery.id)
        )
        audit.record(
            db,
            "gallery.export_cleaned",
            actor_user_id=ctx.user.id,
            studio_id=ctx.studio_id,
            entity_type="gallery",
            entity_id=gallery.id,
            data={"accounts": len(roots)},
        )
        await db.commit()
    return schemas.ExportCleanupOut(queued=bool(roots))
