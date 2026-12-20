"""The client-facing gallery: access (PIN, album ID + shoot date, selector link), photos,
picking (Selected / Important / Remove + comments), submit, downloads and ZIPs.

Access is a signed, HttpOnly cookie per gallery: `g_<code>` = {gallery, kind, selector?, guest?}.
Selectors (the couple, family) pick; viewers only look; guests (S5) see their own photos.
"""

import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Literal

from fastapi import Request, Response
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import rate_limit, security
from app.core.config import get_settings
from app.core.errors import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    RateLimitedError,
    UnauthorizedError,
    UnprocessableError,
)
from app.features.bookings.models import EventFunction
from app.features.gallery import growth, schemas
from app.features.gallery.images import SCREEN_EDGE, SOCIAL_EDGE, image_url
from app.features.gallery.models import (
    DownloadSize,
    Favourite,
    Gallery,
    GalleryView,
    Mark,
    Pick,
    Selector,
    Visibility,
    allowed_marks,
)
from app.features.gallery.scoring import best_first, sharp_first
from app.features.gallery.watermark import spec_for
from app.features.media.models import Folder, Photo, PhotoStatus
from app.features.notifications.service import notify
from app.features.studios.branding import hides_slate
from app.features.studios.links import social_links
from app.features.studios.models import Studio
from app.integrations.storage import get_storage

COOKIE_TTL = 30 * 86_400
ZIP_LIMIT = 300
# Wrong PIN / album ID tries per gallery, from all IPs together, before new visitors are paused.
WRONG_LIMIT = 30
WRONG_WINDOW = 3600

Kind = Literal["selector", "viewer", "guest"]


def _now() -> datetime:
    return datetime.now(UTC)


def cookie_name(code: str) -> str:
    """The gallery's own access (couple, family, viewers)."""
    return f"g_{code}"


def guest_cookie_name(code: str) -> str:
    """Guest selfie sign-in, kept apart so a guest session never narrows the gallery to one
    person's photos or hides a selection link's PIN screen in the same browser."""
    return f"gu_{code}"


@dataclass
class Access:
    gallery: Gallery
    studio: Studio
    kind: Kind | None
    selector: Selector | None = None
    guest_id: uuid.UUID | None = None


async def load(db: AsyncSession, code: str, request: Request) -> Access:
    await rate_limit.guard_lookups("gallery-code")
    # Gallery and studio in one round trip: every public gallery request starts here.
    row = (
        await db.execute(
            select(Gallery, Studio)
            .join(Studio, Studio.id == Gallery.studio_id)
            .where(Gallery.code == code.upper())
        )
    ).first()
    if row is None:
        await rate_limit.count_miss("gallery-code")  # only codes that don't exist count as guesses
    if row is None or not row[0].published:
        raise NotFoundError("This gallery doesn't exist or isn't shared yet.", code="gallery_not_found")
    gallery, studio = row
    access = Access(gallery=gallery, studio=studio, kind=None)
    payload = security.verify_signed_payload(
        get_settings().secret_key.get_secret_value(),
        request.cookies.get(cookie_name(gallery.code), ""),
    )
    # cookies from before the last PIN / access-mode change carry an older version (none = 1)
    if payload and payload.get("g") == str(gallery.id) and payload.get("v", 1) == gallery.access_version:
        kind = payload.get("k")
        if kind == "selector":
            selector = await db.get(Selector, uuid.UUID(str(payload.get("s"))))
            if selector and selector.gallery_id == gallery.id and selector.token == payload.get("t"):
                access.kind, access.selector = "selector", selector
        elif kind == "viewer":
            access.kind = "viewer"
    return access


def grant(
    response: Response, gallery: Gallery, payload: dict[str, object], *, cookie: str | None = None
) -> None:
    settings = get_settings()
    token = security.sign_payload(
        settings.secret_key.get_secret_value(),
        {"g": str(gallery.id), "v": gallery.access_version, **payload},
        ttl_seconds=COOKIE_TTL,
    )
    response.set_cookie(
        cookie or cookie_name(gallery.code),
        token,
        max_age=COOKIE_TTL,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )


async def _first_date(db: AsyncSession, gallery: Gallery) -> date | None:
    return await db.scalar(
        select(func.min(EventFunction.event_date)).where(EventFunction.order_id == gallery.order_id)
    )


async def request_access(
    db: AsyncSession, code: str, request: Request, response: Response, data: schemas.AccessIn
) -> None:
    access = await load(db, code, request)
    gallery = access.gallery
    await rate_limit.hit(
        f"gallery:{gallery.id}:{rate_limit.client_ip(request)}", limit=20, window_seconds=900
    )
    if gallery.expires_at < _now():
        raise ForbiddenError("This gallery has expired. Contact the studio.", code="gallery_expired")
    selector = None
    if data.selector_token:
        selector = await db.scalar(
            select(Selector).where(Selector.gallery_id == gallery.id, Selector.token == data.selector_token)
        )
        if selector is None:
            raise UnauthorizedError(
                "This link is no longer valid. Ask the studio for a new one.", code="bad_link"
            )
    # Wrong tries are also counted per gallery from every IP together, so spreading guesses over
    # many addresses doesn't help. Family members with their own selection link (a long random
    # token) aren't held back by someone else guessing.
    wrong_key = f"gallery-wrong:{gallery.id}"
    if selector is None and await rate_limit.count(wrong_key, window_seconds=WRONG_WINDOW) >= WRONG_LIMIT:
        raise RateLimitedError(retry_after_seconds=WRONG_WINDOW)
    # The PIN (or album ID + date) is needed for every kind of access.
    if gallery.access_mode == "pin":
        ok = bool(data.pin and gallery.pin_hash and security.verify_password(gallery.pin_hash, data.pin))
        wrong: UnauthorizedError = UnauthorizedError("That PIN isn't right.", code="wrong_pin")
    else:
        first = await _first_date(db, gallery)
        ok = bool(
            data.album_code == gallery.album_id and data.shoot_date and first and data.shoot_date == first
        )
        wrong = UnauthorizedError("The album ID or date doesn't match.", code="wrong_album")
    if not ok:
        tries = await rate_limit.hit(wrong_key, limit=1_000_000, window_seconds=WRONG_WINDOW)
        if tries == WRONG_LIMIT:
            notify(
                db,
                gallery.studio_id,
                "gallery_locked",
                f"Many wrong tries on {gallery.title}"[:160],
                f"Someone typed a wrong {'PIN' if gallery.access_mode == 'pin' else 'album ID or date'} "
                f"{WRONG_LIMIT} times within an hour, so new visitors are paused for up to an hour. "
                "Selection links still work. If this wasn't the family, change the PIN.",
                f"/bookings/{gallery.order_id}?tab=gallery&step=access",
            )
            await db.commit()
        raise wrong
    if selector:
        grant(response, gallery, {"k": "selector", "s": str(selector.id), "t": selector.token})
        selector.last_seen_at = _now()
    else:
        grant(response, gallery, {"k": "viewer"})
    db.add(
        GalleryView(
            gallery_id=gallery.id,
            kind="view",
            actor="selector" if selector else "viewer",
            actor_id=selector.id if selector else None,
            actor_name=selector.name if selector else None,
        )
    )
    await db.commit()


def _watermark(access: Access) -> str | None:
    # Selectors (the couple and family) see clean images; everyone else sees the watermark if on.
    if not access.gallery.watermark or access.kind == "selector":
        return None
    return spec_for(access.studio)


def selection_open(gallery: Gallery, selector: Selector | None) -> bool:
    if not (gallery.selection_enabled and selector and selector.submitted_at is None):
        return False
    return not (gallery.selection_deadline and gallery.selection_deadline < _now())


async def _picked(db: AsyncSession, selector: Selector) -> int:
    return int(
        await db.scalar(
            select(func.count())
            .select_from(Pick)
            .where(Pick.selector_id == selector.id, Pick.mark.in_([Mark.SELECTED, Mark.IMPORTANT]))
        )
        or 0
    )


async def visible_photo_ids(db: AsyncSession, access: Access) -> set[uuid.UUID] | None:
    """None means every photo; a set limits a guest (or a face-only viewer) to their matches."""
    if access.kind == "guest" and access.guest_id:
        from app.features.faces.service import guest_photo_ids

        return await guest_photo_ids(db, access.guest_id)
    if access.kind == "viewer" and access.gallery.visibility == Visibility.FACE_ONLY:
        return set()
    return None


async def gallery_meta(
    db: AsyncSession, code: str, request: Request, selector_token: str | None = None
) -> schemas.PublicGallery:
    access = await load(db, code, request)
    if selector_token and not (access.selector and access.selector.token == selector_token):
        # A personal selection link always opens as that person: ask for the PIN with the link,
        # even if this browser already viewed the gallery some other way.
        access.kind, access.selector = None, None
    g, studio = access.gallery, access.studio
    has_access = access.kind is not None
    expired = g.expires_at < _now()
    folders: list[schemas.PublicFolder] = []
    highlights: list[schemas.Highlight] = []
    me = None
    if has_access:
        visible = await visible_photo_ids(db, access)
        query = (
            select(Folder.id, Folder.name, func.count(Photo.id))
            .join(
                Photo,
                (Photo.folder_id == Folder.id)
                & (Photo.status == PhotoStatus.READY)
                & Photo.display_key.is_not(None),
            )
            .where(Folder.order_id == g.order_id, Folder.hidden.is_(False))
            .group_by(Folder.id, Folder.name, Folder.position)
            .order_by(Folder.position)
        )
        if visible is not None:
            query = query.where(Photo.id.in_(visible or {uuid.uuid4()}))
        # An expired gallery shows no photos (folders, highlights, cover), even to a visitor who
        # opened it before; photo pages and downloads already refuse expired galleries.
        if not expired:
            folders = [
                schemas.PublicFolder(id=fid, name=name, photo_count=n)
                for fid, name, n in await db.execute(query)
            ]
        if g.best_first and not expired:
            highlights = await _highlights(db, access, visible)
        sel = access.selector
        me = schemas.Me(
            kind=access.kind or "viewer",
            name=sel.name if sel else None,
            is_primary=bool(sel and sel.is_primary),
            pick_limit=(sel.pick_limit or g.pick_limit) if sel else None,
            picked=await _picked(db, sel) if sel else 0,
            can_see_others=bool(sel and sel.can_see_others),
            submitted=bool(sel and sel.submitted_at),
            color=sel.color if sel else None,
        )
    cover_key = None
    if g.cover_photo_id and not expired:
        cover_key = await db.scalar(select(Photo.display_key).where(Photo.id == g.cover_photo_id))
    from app.features.subscriptions import entitlements

    branded = await entitlements.has(db, studio.id, entitlements.Feature.CLIENT_BRANDING)
    logo = get_storage().presign_download(studio.logo_key, 3600) if studio.logo_key and branded else None
    can_download = bool(has_access and _can_download(access))
    return schemas.PublicGallery(
        code=g.code,
        title=g.title,
        studio_name=studio.name,
        white_label=await hides_slate(db, studio),
        studio_country=studio.country,
        studio_logo_url=logo,
        brand_color=studio.brand_color if branded else None,
        theme=g.theme,
        access_mode=g.access_mode,
        has_access=has_access,
        cover_url=image_url(cover_key, watermark=_watermark(access)),
        expired=expired,
        face_only=g.visibility == Visibility.FACE_ONLY,
        selection_open=selection_open(g, access.selector),
        marks=allowed_marks(g.selection_marks),
        selection_deadline=g.selection_deadline,
        screenshot_protection=g.screenshot_protection,
        can_download=can_download,
        download_sizes=[s.value for s in _sizes(access)] if can_download else [],
        # Never for the couple or family: only for view-only visitors who have opened the gallery.
        instagram_step=growth.instagram_step(g, studio) if access.kind == "viewer" else None,
        instagram_url=g.instagram_url,
        review_url=studio.google_review_url,
        studio_phone=studio.phone,
        studio_links=social_links(studio),
        me=me,
        folders=folders,
        highlights=highlights,
    )


HIGHLIGHTS = 8


async def _highlights(
    db: AsyncSession, access: Access, visible: set[uuid.UUID] | None
) -> list[schemas.Highlight]:
    """The top photos by the best-first order, from folders the visitor can see."""
    g = access.gallery
    query = (
        select(Photo)
        .join(Folder, Folder.id == Photo.folder_id)
        .where(
            Photo.order_id == g.order_id,
            Photo.status == PhotoStatus.READY,
            Photo.display_key.is_not(None),
            Folder.hidden.is_(False),
        )
    )
    if visible is not None:
        query = query.where(Photo.id.in_(visible or {uuid.uuid4()}))
    wm = _watermark(access)
    return [
        schemas.Highlight(
            id=p.id,
            folder_id=p.folder_id,
            thumb_url=image_url(p.thumb_key, watermark=wm),
            screen_url=image_url(p.display_key, watermark=wm, width=SCREEN_EDGE),
        )
        for p in await db.scalars(best_first(query, g.id).limit(HIGHLIGHTS))
    ]


def _require_access(access: Access) -> None:
    if access.kind is None:
        raise UnauthorizedError("Enter the gallery PIN to continue.", code="gallery_locked")
    if access.gallery.expires_at < _now():
        raise ForbiddenError("This gallery has expired. Contact the studio.", code="gallery_expired")


async def photos(
    db: AsyncSession,
    code: str,
    request: Request,
    folder_id: uuid.UUID,
    offset: int,
    limit: int,
    mark: Mark | None,
    person: uuid.UUID | None = None,
    favourites: bool = False,
) -> schemas.PublicPhotoPage:
    access = await load(db, code, request)
    _require_access(access)
    g = access.gallery
    folder = await db.scalar(
        select(Folder).where(Folder.id == folder_id, Folder.order_id == g.order_id, Folder.hidden.is_(False))
    )
    if folder is None:
        raise NotFoundError("Folder not found.")
    query = select(Photo).where(
        Photo.folder_id == folder.id,
        Photo.status == PhotoStatus.READY,
        Photo.display_key.is_not(None),
    )
    visible = await visible_photo_ids(db, access)
    if visible is not None:
        query = query.where(Photo.id.in_(visible or {uuid.uuid4()}))
    if person and access.kind == "selector":
        from app.features.faces.models import Face

        query = query.where(Photo.id.in_(select(Face.photo_id).where(Face.person_id == person)))
    sel = access.selector
    if mark and sel:
        query = query.join(Pick, (Pick.photo_id == Photo.id) & (Pick.selector_id == sel.id)).where(
            Pick.mark == mark
        )
    if favourites and sel:
        query = query.where(Photo.id.in_(select(Favourite.photo_id).where(Favourite.selector_id == sel.id)))
    total = await db.scalar(select(func.count()).select_from(query.subquery()))
    ordered = sharp_first(query) if g.best_first else query.order_by(Photo.position, Photo.created_at)
    rows = list(await db.scalars(ordered.limit(limit).offset(offset)))
    ids = [p.id for p in rows]
    mine: dict[uuid.UUID, Pick] = {}
    others: dict[uuid.UUID, list[schemas.OtherMark]] = {}
    if sel and ids:
        for pick, other in await db.execute(
            select(Pick, Selector)
            .join(Selector, Selector.id == Pick.selector_id)
            .where(Pick.photo_id.in_(ids), Selector.gallery_id == g.id)
        ):
            if other.id == sel.id:
                mine[pick.photo_id] = pick
            elif sel.can_see_others and pick.mark:
                others.setdefault(pick.photo_id, []).append(
                    schemas.OtherMark(name=other.name, color=other.color, mark=pick.mark)
                )
    wm = _watermark(access)
    return schemas.PublicPhotoPage(
        total=total or 0,
        items=[
            schemas.PublicPhoto(
                id=p.id,
                folder_id=p.folder_id,
                filename=p.original_filename,
                width=p.width,
                height=p.height,
                taken_at=p.taken_at,
                thumb_url=image_url(p.thumb_key, watermark=wm),
                display_url=image_url(p.display_key, watermark=wm),
                screen_url=image_url(p.display_key, watermark=wm, width=SCREEN_EDGE),
                my_mark=mine[p.id].mark if p.id in mine else None,
                my_comment=mine[p.id].comment if p.id in mine else None,
                others=others.get(p.id, []),
            )
            for p in rows
        ],
    )


async def _photo_in_gallery(db: AsyncSession, g: Gallery, photo_id: uuid.UUID) -> Photo:
    photo = await db.scalar(
        select(Photo)
        .join(Folder, Folder.id == Photo.folder_id)
        .where(Photo.id == photo_id, Photo.order_id == g.order_id, Folder.hidden.is_(False))
    )
    if photo is None:
        raise NotFoundError("Photo not found.")
    return photo


async def set_pick(
    db: AsyncSession, code: str, request: Request, photo_id: uuid.UUID, data: schemas.PickIn
) -> schemas.PickOut:
    access = await load(db, code, request)
    _require_access(access)
    sel = access.selector
    if sel is None:
        raise ForbiddenError("This link is for viewing only.", code="view_only")
    g = access.gallery
    if not selection_open(g, sel):
        raise ConflictError("Selection is closed for this gallery.", code="selection_closed")
    if data.mark is not None and data.mark not in allowed_marks(g.selection_marks):
        raise UnprocessableError("This gallery doesn't offer that choice.", code="mark_not_offered")
    await _photo_in_gallery(db, g, photo_id)
    # One pick at a time per selector, so two taps at once can't both pass the limit check.
    await db.execute(select(Selector.id).where(Selector.id == sel.id).with_for_update())
    pick = await db.scalar(
        select(Pick).where(Pick.selector_id == sel.id, Pick.photo_id == photo_id).with_for_update()
    )
    counted = {Mark.SELECTED, Mark.IMPORTANT}
    limit = sel.pick_limit or g.pick_limit
    if (
        limit
        and data.mark in counted
        and not (pick and pick.mark in counted)
        and await _picked(db, sel) >= limit
    ):
        raise ConflictError(
            f"You've reached your limit of {limit} photos. Unselect one to pick this.",
            code="pick_limit",
        )
    if pick is None:
        pick = Pick(selector_id=sel.id, photo_id=photo_id)
        db.add(pick)
    pick.mark = data.mark
    if "comment" in data.model_fields_set:
        pick.comment = data.comment or None
    sel.last_seen_at = _now()
    await db.commit()
    return schemas.PickOut(
        photo_id=photo_id,
        mark=pick.mark,
        comment=pick.comment,
        picked=await _picked(db, sel),
        pick_limit=limit,
    )


async def submit(db: AsyncSession, code: str, request: Request) -> schemas.Me:
    access = await load(db, code, request)
    _require_access(access)
    sel = access.selector
    if sel is None:
        raise ForbiddenError("This link is for viewing only.", code="view_only")
    if sel.submitted_at is None:
        sel.submitted_at = _now()
        from app.features.notifications.service import notify

        notify(
            db,
            access.gallery.studio_id,
            "selection_submitted",
            f"{sel.name} finished selecting: {access.gallery.title}",
            f"{await _picked(db, sel)} photos picked.",
            f"/bookings/{access.gallery.order_id}",
        )
        await db.commit()
    return schemas.Me(
        kind="selector",
        name=sel.name,
        is_primary=sel.is_primary,
        pick_limit=sel.pick_limit or access.gallery.pick_limit,
        picked=await _picked(db, sel),
        can_see_others=sel.can_see_others,
        submitted=True,
        color=sel.color,
    )


# Marker colours for family members the couple adds; the studio can change them later.
FAMILY_COLORS = ("#7a3b52", "#2f5d62", "#8a5d00", "#4b4f8f", "#6b4e2e", "#3d5a2f")
MAX_SELECTORS = 20  # same cap as the studio's own selector list


async def _primary(db: AsyncSession, code: str, request: Request) -> Access:
    access = await load(db, code, request)
    _require_access(access)
    if not (access.selector and access.selector.is_primary):
        raise ForbiddenError("Only the couple's link can invite family.", code="not_primary")
    return access


async def family(db: AsyncSession, code: str, request: Request) -> list[schemas.FamilyMember]:
    """Family members picking alongside the couple, with their personal links (couple only)."""
    from app.features.gallery.service import selector_link

    access = await _primary(db, code, request)
    # Each member's pick count in the same query (no query per member).
    picked = (
        select(func.count())
        .select_from(Pick)
        .where(Pick.selector_id == Selector.id, Pick.mark.in_([Mark.SELECTED, Mark.IMPORTANT]))
        .scalar_subquery()
    )
    rows = await db.execute(
        select(Selector, picked)
        .where(Selector.gallery_id == access.gallery.id, Selector.is_primary.is_(False))
        .order_by(Selector.created_at)
    )
    return [
        schemas.FamilyMember(
            id=s.id,
            name=s.name,
            link=selector_link(access.gallery, s),
            picked=int(n or 0),
            submitted=s.submitted_at is not None,
        )
        for s, n in rows
    ]


async def add_family(
    db: AsyncSession, code: str, request: Request, data: schemas.FamilyIn
) -> list[schemas.FamilyMember]:
    """The couple adds a parent or sibling as a selector; the studio is told and keeps control."""
    access = await _primary(db, code, request)
    g = access.gallery
    if not selection_open(g, access.selector):
        raise ConflictError("Selection is closed for this gallery.", code="selection_closed")
    existing = list(await db.scalars(select(Selector.color).where(Selector.gallery_id == g.id)))
    if len(existing) >= MAX_SELECTORS:
        raise ConflictError("A gallery can have up to 20 selectors.", code="too_many_selectors")
    color = next((c for c in FAMILY_COLORS if c not in existing), FAMILY_COLORS[len(existing) % 6])
    db.add(
        Selector(
            gallery_id=g.id,
            name=data.name,
            phone=data.phone,
            token=secrets.token_urlsafe(24),
            color=color,
        )
    )
    notify(
        db,
        g.studio_id,
        "selector_added",
        f"{access.selector.name if access.selector else 'The couple'} added {data.name} as a selector",
        g.title,
        f"/bookings/{g.order_id}",
    )
    await db.commit()
    return await family(db, code, request)


def _can_download(access: Access) -> bool:
    g = access.gallery
    return (access.kind == "selector" and g.client_downloads) or (
        access.kind != "selector" and g.guest_downloads
    )


def _sizes(access: Access) -> list[DownloadSize]:
    """The sizes this visitor may download, largest first (the studio's download quality)."""
    if access.kind == "selector":
        return growth.family_sizes(access.gallery)
    return growth.guest_sizes(access.gallery)


async def download(
    db: AsyncSession,
    code: str,
    request: Request,
    photo_id: uuid.UUID,
    size: Literal["social", "web", "original"],
) -> schemas.DownloadOut:
    access = await load(db, code, request)
    _require_access(access)
    if not _can_download(access):
        raise ForbiddenError("Downloads are turned off for this gallery.", code="downloads_off")
    if DownloadSize(size) not in _sizes(access):
        raise ForbiddenError(
            "That size isn't offered for this gallery. Choose a smaller one.",
            code="download_size_not_allowed",
        )
    g = access.gallery
    photo = await _photo_in_gallery(db, g, photo_id)
    visible = await visible_photo_ids(db, access)
    if visible is not None and photo.id not in visible:
        raise NotFoundError("Photo not found.")
    db.add(
        GalleryView(
            gallery_id=g.id,
            kind="download",
            actor=access.kind or "viewer",
            photo_id=photo.id,
            actor_id=access.selector.id if access.selector else access.guest_id,
            actor_name=access.selector.name if access.selector else None,
        )
    )
    await db.commit()
    if size == "original" and access.kind == "selector":
        # Full size for the couple, straight from the studio's Drive: the bytes never pass through
        # our servers.
        from app.features.gallery.drive_links import original_url

        if (url := await original_url(db, g, photo)) is not None:
            return schemas.DownloadOut(url=url)
    # "social": 1080 px, enough for Instagram and WhatsApp; "web": the 2048 px display copy.
    name = photo.original_filename.rsplit(".", 1)[0] + ".webp"
    width = SOCIAL_EDGE if size == "social" else None
    url = image_url(photo.display_key, watermark=_watermark(access), download=name, width=width)
    assert url
    return schemas.DownloadOut(url=url)


async def zip_folder(
    db: AsyncSession,
    code: str,
    request: Request,
    folder_id: uuid.UUID | None,
    marked: bool,
    scope: Literal["folder", "all", "picks", "favourites"] = "folder",
    part: int = 0,
) -> schemas.ZipOut:
    """The visitor's ZIP of web-size copies: a folder, the whole gallery, their album picks or their
    favourites, in parts of up to ZIP_LIMIT photos. A storage link once it is built, or "not ready"
    while a background job builds it (see gallery/zips.py)."""
    access = await load(db, code, request)
    _require_access(access)
    if not _can_download(access):
        raise ForbiddenError("Downloads are turned off for this gallery.", code="downloads_off")
    if marked:
        scope = "picks"
    if scope == "folder" and folder_id is None:
        scope = "all"
    g = access.gallery
    query = (
        select(Photo)
        .join(Folder, Folder.id == Photo.folder_id)
        .where(
            Photo.order_id == g.order_id,
            Photo.status == PhotoStatus.READY,
            Photo.display_key.is_not(None),
            Folder.hidden.is_(False),
        )
    )
    if scope == "folder":
        query = query.where(Photo.folder_id == folder_id)
    if scope in ("picks", "favourites"):
        if access.selector is None:
            raise UnprocessableError("Only selectors have marked photos.", code="view_only")
        if scope == "picks":
            query = query.join(
                Pick, (Pick.photo_id == Photo.id) & (Pick.selector_id == access.selector.id)
            ).where(Pick.mark.in_([Mark.SELECTED, Mark.IMPORTANT]))
        else:
            query = query.join(
                Favourite, (Favourite.photo_id == Photo.id) & (Favourite.selector_id == access.selector.id)
            )
    visible = await visible_photo_ids(db, access)
    if visible is not None:
        query = query.where(Photo.id.in_(visible or {uuid.uuid4()}))
    total = int(await db.scalar(select(func.count()).select_from(query.subquery())) or 0)
    parts = max(1, -(-total // ZIP_LIMIT))
    if part < 0 or part >= parts:
        raise NotFoundError("That part of the download doesn't exist.", code="zip_part_missing")
    rows = list(
        await db.scalars(
            query.order_by(Folder.position, Photo.position).offset(part * ZIP_LIMIT).limit(ZIP_LIMIT)
        )
    )
    if not rows:
        raise UnprocessableError("There are no photos to download here yet.", code="nothing_to_download")
    from app.features.gallery.zips import LINK_SECONDS, ready_or_queue, zip_key

    wm = _watermark(access)
    # Guests limited to the social size get 1080 px copies in the ZIP too.
    width = SOCIAL_EDGE if DownloadSize.WEB not in _sizes(access) else None
    photo_ids = [p.id for p in rows]
    key = zip_key(g.id, photo_ids, wm, datetime.now(UTC), width)
    if not await ready_or_queue(key, photo_ids, wm, width):
        return schemas.ZipOut(ready=False, photo_count=len(rows), part=part, parts=parts)
    db.add(GalleryView(gallery_id=g.id, kind="download", actor=access.kind or "viewer", count=len(rows)))
    await db.commit()
    suffix = "" if parts == 1 else f"-part{part + 1}"
    url = get_storage().presign_download(key, LINK_SECONDS, filename=f"{g.code}{suffix}.zip")
    return schemas.ZipOut(ready=True, url=url, photo_count=len(rows), part=part, parts=parts)


def _selector_of(access: Access) -> Selector:
    _require_access(access)
    if access.selector is None:
        raise ForbiddenError("Favourites are for the family's selection links.", code="view_only")
    return access.selector


async def favourites(db: AsyncSession, code: str, request: Request) -> list[uuid.UUID]:
    """This family member's private hearts (nobody else sees them, the studio included)."""
    sel = _selector_of(await load(db, code, request))
    return list(
        await db.scalars(
            select(Favourite.photo_id).where(Favourite.selector_id == sel.id).order_by(Favourite.created_at)
        )
    )


async def set_favourite(db: AsyncSession, code: str, request: Request, photo_id: uuid.UUID, on: bool) -> None:
    access = await load(db, code, request)
    sel = _selector_of(access)
    await _photo_in_gallery(db, access.gallery, photo_id)
    existing = await db.get(Favourite, (sel.id, photo_id))
    if on and existing is None:
        if (await db.scalar(select(func.count()).where(Favourite.selector_id == sel.id)) or 0) >= 2000:
            raise ConflictError("That's a lot of favourites. Remove some first.", code="too_many_favourites")
        db.add(Favourite(selector_id=sel.id, photo_id=photo_id))
    elif not on and existing is not None:
        await db.delete(existing)
    await db.commit()


async def favourites_to_picks(db: AsyncSession, code: str, request: Request) -> schemas.FavouritesPicked:
    """Marks every favourite Selected (up to the pick limit), for building the album from them.

    One pass and one commit for the whole list, oldest favourite first. Favourites already marked
    Selected or Important stay as they are and count as picked; photos in hidden folders are left out.
    """
    access = await load(db, code, request)
    sel = _selector_of(access)
    g = access.gallery
    ids = list(
        await db.scalars(
            select(Favourite.photo_id)
            .join(Photo, Photo.id == Favourite.photo_id)
            .join(Folder, Folder.id == Photo.folder_id)
            .where(Favourite.selector_id == sel.id, Photo.order_id == g.order_id, Folder.hidden.is_(False))
            .order_by(Favourite.created_at)
        )
    )
    if not ids:
        return schemas.FavouritesPicked(picked=0, skipped=0)
    if not selection_open(g, sel):
        raise ConflictError("Selection is closed for this gallery.", code="selection_closed")
    if Mark.SELECTED not in allowed_marks(g.selection_marks):
        raise UnprocessableError("This gallery doesn't offer that choice.", code="mark_not_offered")
    # Same lock as set_pick, so a tap at the same moment can't push past the limit.
    await db.execute(select(Selector.id).where(Selector.id == sel.id).with_for_update())
    existing = {
        p.photo_id: p
        for p in await db.scalars(
            select(Pick).where(Pick.selector_id == sel.id, Pick.photo_id.in_(ids)).with_for_update()
        )
    }
    counted = {Mark.SELECTED, Mark.IMPORTANT}
    limit = sel.pick_limit or g.pick_limit
    room = limit - await _picked(db, sel) if limit else None
    picked = skipped = 0
    for photo_id in ids:
        pick = existing.get(photo_id)
        if pick is not None and pick.mark in counted:
            picked += 1
            continue
        if room is not None and room <= 0:
            skipped += 1
            continue
        if pick is None:
            pick = Pick(selector_id=sel.id, photo_id=photo_id)
            db.add(pick)
        pick.mark = Mark.SELECTED
        picked += 1
        if room is not None:
            room -= 1
    sel.last_seen_at = _now()
    await db.commit()
    return schemas.FavouritesPicked(picked=picked, skipped=skipped)


async def people(db: AsyncSession, code: str, request: Request) -> list[object]:
    """People in this booking, for the selectors' people filter."""
    access = await load(db, code, request)
    _require_access(access)
    if access.kind != "selector":
        raise ForbiddenError("Only the family's selection links can browse by person.", code="view_only")
    from app.features.faces.guests import people_for_order

    # People in at least 3 photos: fewer are usually passers-by, not worth a filter.
    return [p for p in await people_for_order(db, access.gallery.order_id) if p.photo_count >= 3]


async def name_person(
    db: AsyncSession, code: str, request: Request, person_id: uuid.UUID, name: str | None
) -> None:
    """The couple names someone in the people row ("Dadi", "Rohan"); the studio sees the name too."""
    from app.features.faces.models import Person

    access = await load(db, code, request)
    _require_access(access)
    if access.selector is None or not access.selector.is_primary:
        raise ForbiddenError("Only the couple's link can name people.", code="view_only")
    person = await db.scalar(
        select(Person).where(Person.id == person_id, Person.order_id == access.gallery.order_id)
    )
    if person is None:
        raise NotFoundError("Person not found.")
    person.name = name
    await db.commit()
