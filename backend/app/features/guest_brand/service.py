"""Guest page looks: the studio's, each event's own, their images, and what the guest page receives.

Images are uploaded straight to storage with a signed URL, then checked here (this studio's upload
folder, size, real PNG/JPEG/WebP) and re-encoded to WebP: that strips EXIF and GPS data, applies the
camera's rotation and caps the size, so the guest page never downloads a 10 MB original over 4G.
"""

from __future__ import annotations

import asyncio
import io
import uuid
from typing import Literal

from PIL import Image, ImageOps
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import UnprocessableError
from app.core.permissions import Capability
from app.features.audit import service as audit
from app.features.gallery.images import image_url
from app.features.gallery.models import Gallery
from app.features.guest_brand import look as looks
from app.features.guest_brand import schemas
from app.features.guest_brand.models import GuestBrand
from app.features.studios.dependencies import StudioContext
from app.features.studios.models import Studio
from app.integrations.storage import get_storage, sniff_image

MAX_BYTES: dict[str, int] = {"cover": 10 * 1024 * 1024, "logo": 2 * 1024 * 1024}
MAX_EDGE: dict[str, int] = {"cover": 2400, "logo": 800}
MAX_PIXELS = 40_000_000  # refuse decompression bombs before decoding
COVER_WIDTH, COVER_SMALL_WIDTH, LOGO_WIDTH = 1600, 828, 480
_EXT = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}


def _prefix(studio_id: uuid.UUID) -> str:
    return f"studios/{studio_id}/guest-brand/"


def _incoming(studio_id: uuid.UUID) -> str:
    return f"{_prefix(studio_id)}incoming/"


def load_look(stored: dict[str, object] | None) -> schemas.GuestLook:
    """A saved look, tolerant of fields that no longer validate (each falls back to the default)."""
    base = schemas.GuestLook().model_dump()
    for key, value in (stored or {}).items():
        if key in base:
            try:
                base = schemas.GuestLook.model_validate({**base, key: value}).model_dump()
            except ValueError:
                continue
    return schemas.GuestLook.model_validate(base)


async def white_label_allowed(db: AsyncSession, studio_id: uuid.UUID) -> bool:
    """Whether the studio's current plan includes white label (read-only: no subscription is made)."""
    from app.features.subscriptions.models import Plan, Subscription

    allowed = await db.scalar(
        select(Plan.white_label)
        .join(Subscription, Subscription.plan_id == Plan.id)
        .where(Subscription.studio_id == studio_id)
        .order_by(Subscription.created_at.desc())
        .limit(1)
    )
    if allowed is None:  # no subscription yet: the trial plan a new studio gets (subscriptions.ensure)
        allowed = await db.scalar(
            select(Plan.white_label)
            .where(Plan.is_public.is_(True))
            .order_by(Plan.ai_events_included.desc(), Plan.sort_order.desc())
            .limit(1)
        )
    return bool(allowed)


async def _studio_row(db: AsyncSession, studio_id: uuid.UUID) -> GuestBrand | None:
    return await db.scalar(
        select(GuestBrand).where(GuestBrand.studio_id == studio_id, GuestBrand.gallery_id.is_(None))
    )


async def _event_row(db: AsyncSession, gallery: Gallery) -> GuestBrand | None:
    return await db.scalar(
        select(GuestBrand).where(
            GuestBrand.studio_id == gallery.studio_id, GuestBrand.gallery_id == gallery.id
        )
    )


def options() -> schemas.GuestBrandOptions:
    return schemas.GuestBrandOptions(templates=looks.templates(), fonts=looks.font_options())


async def _out(
    db: AsyncSession,
    studio: Studio,
    row: GuestBrand | None,
    *,
    scope: Literal["studio", "event"],
    saved: bool,
    event_title: str | None = None,
) -> schemas.GuestBrandOut:
    look = load_look(row.look if row else None)
    p = looks.palette(look)
    logo = row.logo_key if row else None
    return schemas.GuestBrandOut(
        scope=scope,
        saved=saved,
        look=look,
        palette=p,
        contrast_notes=looks.contrast_notes(look, p),
        cover_key=row.cover_key if row else None,
        logo_key=logo,
        cover_url=image_url(row.cover_key, width=COVER_WIDTH) if row and row.cover_key else None,
        logo_url=_logo_url(logo, studio),
        studio_name=studio.name,
        event_title=event_title,
        white_label=studio.white_label,
        white_label_allowed=await white_label_allowed(db, studio.id),
    )


def _logo_url(key: str | None, studio: Studio) -> str | None:
    if key:
        return image_url(key, width=LOGO_WIDTH)
    return get_storage().presign_download(studio.logo_key, 3600) if studio.logo_key else None


# --- studio look ----------------------------------------------------------------------------------


async def get_studio(db: AsyncSession, ctx: StudioContext) -> schemas.GuestBrandOut:
    ctx.require(Capability.MEDIA_MANAGE)
    row = await _studio_row(db, ctx.studio_id)
    return await _out(db, ctx.studio, row, scope="studio", saved=row is not None)


async def save_studio(
    db: AsyncSession, ctx: StudioContext, body: schemas.GuestBrandIn
) -> schemas.GuestBrandOut:
    ctx.require(Capability.STUDIO_MANAGE)
    row = await _studio_row(db, ctx.studio_id)
    if row is None:
        row = GuestBrand(studio_id=ctx.studio_id, gallery_id=None)
        db.add(row)
    dropped = await _apply(db, ctx, row, body)
    audit.record(
        db,
        "guest_brand.updated",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="studio",
        entity_id=ctx.studio_id,
        data={"template": body.look.template},
    )
    await db.commit()
    await _cleanup(db, ctx.studio_id, dropped)
    return await _out(db, ctx.studio, row, scope="studio", saved=True)


# --- an event's own look --------------------------------------------------------------------------


async def _gallery(db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID) -> Gallery:
    from app.features.gallery.service import get_or_create

    return await get_or_create(db, ctx, order_id)  # MEDIA_MANAGE, this studio's booking or 404


async def get_event(db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID) -> schemas.GuestBrandOut:
    gallery = await _gallery(db, ctx, order_id)
    own = await _event_row(db, gallery)
    row = own or await _studio_row(db, ctx.studio_id)
    return await _out(db, ctx.studio, row, scope="event", saved=own is not None, event_title=gallery.title)


async def save_event(
    db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID, body: schemas.GuestBrandIn
) -> schemas.GuestBrandOut:
    gallery = await _gallery(db, ctx, order_id)
    row = await _event_row(db, gallery)
    if row is None:
        row = GuestBrand(studio_id=ctx.studio_id, gallery_id=gallery.id)
        db.add(row)
    dropped = await _apply(db, ctx, row, body)
    audit.record(
        db,
        "guest_brand.updated",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="gallery",
        entity_id=gallery.id,
        data={"template": body.look.template},
    )
    await db.commit()
    await _cleanup(db, ctx.studio_id, dropped)
    return await _out(db, ctx.studio, row, scope="event", saved=True, event_title=gallery.title)


async def reset_event(db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID) -> schemas.GuestBrandOut:
    """The event goes back to the studio's look."""
    gallery = await _gallery(db, ctx, order_id)
    row = await _event_row(db, gallery)
    dropped: list[str] = []
    if row is not None:
        dropped = [k for k in (row.cover_key, row.logo_key) if k]
        await db.delete(row)
        audit.record(
            db,
            "guest_brand.reset",
            actor_user_id=ctx.user.id,
            studio_id=ctx.studio_id,
            entity_type="gallery",
            entity_id=gallery.id,
        )
        await db.commit()
        await _cleanup(db, ctx.studio_id, dropped)
    studio_row = await _studio_row(db, ctx.studio_id)
    return await _out(db, ctx.studio, studio_row, scope="event", saved=False, event_title=gallery.title)


# --- images ---------------------------------------------------------------------------------------


def upload_ticket(ctx: StudioContext, body: schemas.BrandUploadIn) -> schemas.BrandUploadOut:
    ctx.require(Capability.MEDIA_MANAGE)
    limit = MAX_BYTES[body.kind]
    if body.size_bytes > limit:
        raise UnprocessableError(
            f"The {body.kind} must be under {limit // (1024 * 1024)} MB.", code="file_too_large"
        )
    key = f"{_incoming(ctx.studio_id)}{body.kind}-{uuid.uuid4().hex}.{_EXT[body.content_type]}"
    signed = get_storage().presign_upload(key, body.content_type, limit)
    return schemas.BrandUploadOut(
        key=key,
        upload_url=signed.url,
        method=signed.method,
        headers=signed.headers,
        expires_in=signed.expires_in,
    )


def _reencode(data: bytes, kind: str) -> bytes:
    """A clean WebP: rotated upright, no metadata, at most MAX_EDGE px. Raises ValueError if unreadable."""
    try:
        with Image.open(io.BytesIO(data)) as probe:
            width, height = probe.size
            if width * height > MAX_PIXELS:
                raise ValueError("too many pixels")
            image = ImageOps.exif_transpose(probe)
            image.load()
    except (OSError, Image.DecompressionBombError) as exc:
        raise ValueError("unreadable image") from exc
    image.thumbnail((MAX_EDGE[kind], MAX_EDGE[kind]), Image.Resampling.LANCZOS)
    out = io.BytesIO()
    if kind == "logo":
        image.convert("RGBA").save(out, "WEBP", quality=90, method=4)
    else:
        image.convert("RGB").save(out, "WEBP", quality=82, method=4)
    return out.getvalue()


async def _in_use(db: AsyncSession, studio_id: uuid.UUID, key: str) -> bool:
    found = await db.scalar(
        select(GuestBrand.id)
        .where(
            GuestBrand.studio_id == studio_id, or_(GuestBrand.cover_key == key, GuestBrand.logo_key == key)
        )
        .limit(1)
    )
    return found is not None


async def _resolve(
    db: AsyncSession, ctx: StudioContext, kind: str, wanted: str | None, current: str | None
) -> str | None:
    """The key to store for one image: kept, removed, or a new upload checked and re-encoded."""
    if wanted is None or wanted == current:
        return wanted
    if wanted.startswith(_incoming(ctx.studio_id)) and "/" not in wanted.removeprefix(
        _incoming(ctx.studio_id)
    ):
        storage = get_storage()
        info = await storage.head(wanted)
        if info is None:
            raise UnprocessableError("Upload not found. Please upload the file again.", code="invalid_upload")
        limit = MAX_BYTES[kind]
        if info.size > limit or sniff_image(await storage.read_prefix(wanted, 16)) is None:
            await storage.delete(wanted)
            raise UnprocessableError(
                f"The {kind} must be a PNG, JPEG or WebP image under {limit // (1024 * 1024)} MB.",
                code="invalid_image",
            )
        try:
            clean = await asyncio.to_thread(_reencode, await storage.get(wanted), kind)
        except ValueError:
            await storage.delete(wanted)
            raise UnprocessableError(
                f"The {kind} couldn't be read. Try a different PNG, JPEG or WebP image.", code="invalid_image"
            ) from None
        key = f"{_prefix(ctx.studio_id)}{kind}-{uuid.uuid4().hex}.webp"
        await storage.put(key, clean, "image/webp")
        await storage.delete(wanted)
        return key
    # An image this studio already uses on another look (an event's look starts as a copy of the studio's).
    if wanted.startswith(_prefix(ctx.studio_id)) and await _in_use(db, ctx.studio_id, wanted):
        return wanted
    raise UnprocessableError("Upload not found. Please upload the file again.", code="invalid_upload")


async def _apply(
    db: AsyncSession, ctx: StudioContext, row: GuestBrand, body: schemas.GuestBrandIn
) -> list[str]:
    """Writes the look and images onto the row; returns keys it no longer uses."""
    cover = await _resolve(db, ctx, "cover", body.cover_key, row.cover_key)
    logo = await _resolve(db, ctx, "logo", body.logo_key, row.logo_key)
    dropped = [k for k in (row.cover_key, row.logo_key) if k and k not in (cover, logo)]
    row.look = body.look.model_dump(mode="json")
    row.cover_key, row.logo_key = cover, logo
    return dropped


async def _cleanup(db: AsyncSession, studio_id: uuid.UUID, keys: list[str]) -> None:
    """Deletes images no look of this studio uses any more (after the change is committed)."""
    for key in dict.fromkeys(keys):
        if not await _in_use(db, studio_id, key):
            await get_storage().delete(key)


# --- the guest page -------------------------------------------------------------------------------


async def page_look(db: AsyncSession, gallery: Gallery, studio: Studio) -> schemas.GuestPageLook | None:
    """The look the guest page draws: the event's own, else the studio's; None keeps the event theme."""
    row = await _event_row(db, gallery) or await _studio_row(db, studio.id)
    if row is None:
        return None
    look = load_look(row.look)
    return schemas.GuestPageLook(
        template=look.template,
        mode="dark" if looks.is_dark(looks.page_colour(look)) else "light",
        corners=look.corners,
        grid=look.grid,
        buttons=look.buttons,
        hero=look.hero,
        cover_fit=look.cover_fit,
        focal_x=look.focal_x,
        focal_y=look.focal_y,
        overlay=look.overlay,
        display_name=look.display_name,
        event_title=look.event_title if row.gallery_id else None,
        welcome=look.welcome,
        cover_url=image_url(row.cover_key, width=COVER_WIDTH) if row.cover_key else None,
        cover_small_url=image_url(row.cover_key, width=COVER_SMALL_WIDTH) if row.cover_key else None,
        logo_url=_logo_url(row.logo_key, studio),
        palette=looks.palette(look),
        heading_font=look.heading_font,
        body_font=look.body_font,
        fonts=looks.page_fonts(look),
    )
