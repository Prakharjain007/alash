"""Guest app rules (TF1: find my photos) and the studio people view / QR poster.

The router handles cookies and redirects; everything that reads or writes the database is here.
Face matching itself is in `service.py`.
"""

import io
import uuid
from collections import Counter
from datetime import UTC, date, datetime, timedelta

import segno
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute
from sqlalchemy.sql.elements import ColumnElement

from app.core import rate_limit, security
from app.core.config import get_settings
from app.core.errors import (
    ForbiddenError,
    NotFoundError,
    ServiceUnavailableError,
    UnauthorizedError,
    UnprocessableError,
)
from app.core.permissions import Capability
from app.features.audit import service as audit
from app.features.auth.models import OtpCode
from app.features.bookings.models import EventFunction
from app.features.faces import schemas, service
from app.features.faces.models import Face, Guest, GuestMatch, Person
from app.features.gallery import growth
from app.features.gallery.images import SCREEN_EDGE, SOCIAL_EDGE, image_url
from app.features.gallery.models import Gallery
from app.features.gallery.service import get_or_create
from app.features.gallery.watermark import spec_for
from app.features.media.models import Folder, Photo, PhotoStatus
from app.features.notifications.service import send
from app.features.studios.dependencies import StudioContext
from app.features.studios.links import social_links
from app.features.studios.models import Studio
from app.integrations import google
from app.integrations.storage import get_storage
from app.integrations.whatsapp import get_whatsapp

CONSENT_VERSION = "2026-11"


def _now() -> datetime:
    return datetime.now(UTC)


# --- event and guest lookup ------------------------------------------------------------------


async def get_event(db: AsyncSession, guest_code: str) -> tuple[Gallery, Studio]:
    await rate_limit.guard_lookups("guest-code")
    gallery = await db.scalar(select(Gallery).where(Gallery.guest_code == guest_code))
    if gallery is None:
        await rate_limit.count_miss("guest-code")  # only codes that don't exist count as guesses
    if gallery is None or not gallery.published or gallery.expires_at < _now():
        raise NotFoundError(
            "This event isn't available. Check the code with the studio.", code="event_not_found"
        )
    return gallery, await db.get_one(Studio, gallery.studio_id)


async def guest_from_cookie(db: AsyncSession, gallery: Gallery, cookie: str) -> Guest | None:
    payload = security.verify_signed_payload(get_settings().secret_key.get_secret_value(), cookie)
    if not payload or payload.get("g") != str(gallery.id) or payload.get("k") != "guest":
        return None
    guest = await db.get(Guest, uuid.UUID(str(payload["u"])))
    return guest if guest and guest.gallery_id == gallery.id else None


def require_guest(guest: Guest | None) -> Guest:
    """Any guest who has started, signed in or not (search needs no sign-in, decision 2026-11-26)."""
    if guest is None:
        raise UnauthorizedError("Agree to the photo search first.", code="guest_signin")
    return guest


def is_identified(guest: Guest | None) -> bool:
    """Signed in with WhatsApp or Google: needed only to send photos to WhatsApp or save them all."""
    return bool(guest and (guest.phone or guest.google_sub))


async def start_guest(db: AsyncSession, gallery: Gallery) -> Guest:
    """A guest who agreed to the search without signing in. Holds no name, number or face data."""
    guest = Guest(gallery_id=gallery.id)
    db.add(guest)
    await db.flush()
    return guest


async def _merge_into(db: AsyncSession, current: Guest | None, found: Guest) -> Guest:
    """Signing in after searching keeps the matches the guest already has. If this number or Google
    account already has a guest for the event, the anonymous guest's matches move to it."""
    if current is None or current.id == found.id or is_identified(current):
        return found
    await db.execute(update(GuestMatch).where(GuestMatch.guest_id == current.id).values(guest_id=found.id))
    if found.consent_at is None and current.consent_at is not None:
        found.consent_at, found.consent_version = current.consent_at, current.consent_version
    if current.last_match_at and (found.last_match_at is None or current.last_match_at > found.last_match_at):
        found.last_match_at = current.last_match_at
    if found.details_at is None and current.details_at is not None:
        # the details form answered on this device moves across too
        found.details_at, found.may_contact = current.details_at, current.may_contact
        found.name = found.name or current.name
        found.email = found.email or current.email
        found.contact_phone = found.contact_phone or current.contact_phone
    await db.execute(delete(Guest).where(Guest.id == current.id))
    return found


def event_info(
    gallery: Gallery, studio: Studio, guest: Guest | None, *, hidden: bool = False
) -> schemas.GuestEvent:
    ask = growth.guest_details(gallery)
    return schemas.GuestEvent(
        instagram_step=growth.instagram_step(gallery, studio),
        details=ask if ask.asks_anything() else None,
        details_done=bool(guest and guest.details_at),
        phone_verified=bool(guest and guest.phone),
        download_size="web" if "web" in growth.guest_sizes(gallery) else "social",
        title=gallery.title,
        studio_name=studio.name,
        white_label=hidden,
        studio_country=studio.country,
        studio_logo_url=get_storage().presign_download(studio.logo_key, 3600) if studio.logo_key else None,
        brand_color=studio.brand_color,
        google_enabled=google.is_configured(get_settings()),
        whatsapp_enabled=get_settings().whatsapp_enabled,
        signed_in=is_identified(guest),
        name=guest.name if guest else None,
        consented=bool(guest and guest.consent_at),
        matched=bool(guest and guest.last_match_at),
        downloads=gallery.guest_downloads,
        instagram_url=gallery.instagram_url,
        review_url=studio.google_review_url,
        slate_review_url=None if hidden else get_settings().slate_review_url,
        studio_phone=studio.phone,
        studio_links=social_links(studio),
        theme=gallery.theme,
    )


async def event_place(db: AsyncSession, gallery: Gallery) -> tuple[date | None, date | None, str | None]:
    """When and where the wedding was, from its functions, for the guest page header."""
    rows = (
        await db.execute(
            select(EventFunction.event_date, EventFunction.venue)
            .where(EventFunction.order_id == gallery.order_id, EventFunction.studio_id == gallery.studio_id)
            .order_by(EventFunction.event_date, EventFunction.position)
        )
    ).all()
    dates = [d for d, _ in rows if d is not None]
    # The most used venue; on a tie the later one, usually the wedding itself.
    venues = Counter(v.strip() for _, v in reversed(rows) if v and v.strip())
    first, last = (dates[0], dates[-1]) if dates else (None, None)
    return first, (last if last != first else None), (venues.most_common(1)[0][0] if venues else None)


# --- sign-in -------------------------------------------------------------------------------------


async def send_code(db: AsyncSession, studio: Studio, phone: str) -> None:
    """Sends a 6-digit code on WhatsApp (guests sign in with WhatsApp, no app or password)."""
    if not get_settings().whatsapp_enabled:
        raise ServiceUnavailableError(
            "WhatsApp sign-in isn't available yet. Use Google.", code="whatsapp_off"
        )
    await rate_limit.hit(f"guest-otp:{phone}", limit=3, window_seconds=600)
    key = f"guest:{phone}"
    code = security.new_otp()
    await db.execute(
        update(OtpCode).where(OtpCode.phone == key, OtpCode.consumed_at.is_(None)).values(consumed_at=_now())
    )
    db.add(
        OtpCode(
            phone=key,
            code_hash=security.hash_token(f"{key}:{code}"),
            expires_at=_now() + timedelta(minutes=10),
        )
    )
    await db.commit()
    # Sent inline (not queued) because job arguments are stored and must not hold the code.
    await get_whatsapp().send_template(to=phone, template="guest_code", params=[studio.name, code])


async def verify_code(
    db: AsyncSession, gallery: Gallery, body: schemas.VerifyIn, current: Guest | None = None
) -> Guest:
    """Checks the code and returns the (possibly new) guest. The caller grants the cookie, then commits."""
    key = f"guest:{body.phone}"
    otp = await db.scalar(
        select(OtpCode)
        .where(OtpCode.phone == key, OtpCode.consumed_at.is_(None), OtpCode.expires_at > _now())
        .order_by(OtpCode.created_at.desc())
        .limit(1)
        .with_for_update()
    )
    if otp is None:
        raise UnauthorizedError("That code is incorrect or has expired.", code="invalid_otp")
    otp.attempts += 1
    if otp.attempts > 5 or not security.constant_time_equals(
        otp.code_hash, security.hash_token(f"{key}:{body.code}")
    ):
        if otp.attempts > 5:
            otp.consumed_at = _now()
        await db.commit()
        raise UnauthorizedError("That code is incorrect or has expired.", code="invalid_otp")
    otp.consumed_at = _now()
    guest = await db.scalar(select(Guest).where(Guest.gallery_id == gallery.id, Guest.phone == body.phone))
    if guest is None and current is not None and not is_identified(current):
        guest = current  # the guest searched first: sign in on the same record
        guest.phone = body.phone
        guest.name = body.name or guest.name
    elif guest is None:
        guest = Guest(gallery_id=gallery.id, phone=body.phone, name=body.name)
        db.add(guest)
    else:
        guest = await _merge_into(db, current, guest)
        if body.name:
            guest.name = body.name
    await db.commit()
    return guest


def google_redirect_uri() -> str:
    return f"{get_settings().api_public_url.rstrip('/')}/api/v1/guest/google/callback"


async def google_start_url(db: AsyncSession, guest_code: str) -> str:
    await get_event(db, guest_code)
    settings = get_settings()
    if not google.is_configured(settings):
        raise UnprocessableError("Google sign-in isn't available here.", code="google_not_configured")
    nonce, verifier = security.new_token(), security.new_token()
    state = security.sign_payload(
        settings.secret_key.get_secret_value(),
        {"code": guest_code, "nonce": nonce, "verifier": verifier},
        ttl_seconds=600,
    )
    return google.authorization_url(
        settings, state=state, nonce=nonce, verifier=verifier, redirect=google_redirect_uri()
    )


async def google_sign_in(
    db: AsyncSession, code: str, state: str, cookies: dict[str, str] | None = None
) -> tuple[str, Gallery, Guest] | None:
    """Finishes Google sign-in. Returns None when the state is missing or forged."""
    settings = get_settings()
    saved = security.verify_signed_payload(settings.secret_key.get_secret_value(), state)
    if not code or saved is None:
        return None
    guest_code = str(saved["code"])
    gallery, _ = await get_event(db, guest_code)
    identity = await google.exchange_code(
        settings,
        code=code,
        verifier=str(saved["verifier"]),
        nonce=str(saved["nonce"]),
        redirect=google_redirect_uri(),
    )
    from app.features.gallery.public import guest_cookie_name

    current = await guest_from_cookie(db, gallery, (cookies or {}).get(guest_cookie_name(gallery.code), ""))
    guest = await db.scalar(
        select(Guest).where(Guest.gallery_id == gallery.id, Guest.google_sub == identity.sub)
    )
    if guest is None and current is not None and not is_identified(current):
        guest = current  # the guest searched first: sign in on the same record
        guest.google_sub, guest.email = identity.sub, identity.email
        guest.name = guest.name or identity.name
    elif guest is None:
        guest = Guest(
            gallery_id=gallery.id, google_sub=identity.sub, email=identity.email, name=identity.name
        )
        db.add(guest)
    else:
        guest = await _merge_into(db, current, guest)
    await db.commit()
    return guest_code, gallery, guest


# --- consent, matching, results ------------------------------------------------------------------


async def give_consent(db: AsyncSession, guest: Guest, accept: bool) -> None:
    if not accept:
        raise UnprocessableError(
            "You need to agree before we can look for your photos.", code="consent_required"
        )
    guest.consent_at, guest.consent_version = _now(), CONSENT_VERSION
    await db.commit()


def _fill(ask: str, value: str | None, label: str, missing: list[str]) -> str | None:
    """The value to keep for one field: nothing when it isn't asked, and a note when it's required."""
    if ask == "off":
        return None
    if ask == "required" and not value:
        missing.append(label)
    return value or None


async def save_details(
    db: AsyncSession, gallery: Gallery, guest: Guest, body: schemas.GuestDetailsIn
) -> None:
    """The details form, after consent and before the search. Only the fields the studio asks for
    are kept; they are deleted with the event like every other guest record."""
    if guest.consent_at is None:
        raise ForbiddenError("Agree to the photo search first.", code="consent_required")
    ask = growth.guest_details(gallery)
    if not ask.asks_anything():
        raise UnprocessableError("This event doesn't ask for any details.", code="details_not_asked")
    missing: list[str] = []
    name = _fill(ask.name, body.name or guest.name, "your name", missing)
    email = _fill(ask.email, body.email or guest.email, "your email", missing)
    verify_mobile = ask.mobile == "required" and get_settings().whatsapp_enabled
    if verify_mobile:
        # A required mobile is checked with the WhatsApp code sign-in; a typed number isn't enough.
        if not guest.phone:
            raise UnprocessableError(
                "Confirm your WhatsApp number with the code we send first.", code="mobile_not_verified"
            )
        mobile = None
    else:
        mobile = _fill(ask.mobile, guest.phone or body.mobile, "your mobile number", missing)
    if missing:
        raise UnprocessableError(
            f"Please add {' and '.join(missing)}.", code="details_required", details={"missing": missing}
        )
    guest.name = name if ask.name != "off" else guest.name
    guest.email = email if ask.email != "off" else guest.email
    if mobile and mobile != guest.phone:
        guest.contact_phone = mobile
    guest.may_contact = body.may_contact
    guest.details_at = _now()
    await db.commit()


async def match(
    db: AsyncSession, gallery: Gallery, guest: Guest, selfies: list[bytes], liveness: str
) -> schemas.MatchOut:
    """Matches selfies within this one event. The selfie bytes are never written anywhere."""
    if not gallery.ai_enabled:
        raise ForbiddenError("Photo search by selfie isn't turned on for this event.", code="ai_off")
    if guest.consent_at is None:
        raise ForbiddenError("Agree to the photo search first.", code="consent_required")
    if guest.details_at is None and growth.guest_details(gallery).asks_anything():
        raise ForbiddenError("Fill in your details first.", code="details_required")
    if liveness != "passed":
        raise UnprocessableError("Blink when asked, so we know it's really you.", code="liveness_failed")
    await rate_limit.hit(f"guest-match:{guest.id}", limit=10, window_seconds=3600)
    found = await service.match_selfies(db, guest, gallery.order_id, selfies)
    return schemas.MatchOut(found=found)


async def find_more(db: AsyncSession, gallery: Gallery, guest: Guest) -> schemas.FindMoreOut:
    """'Find more of my photos': searches this event again with the guest's own matched photos."""
    if not gallery.ai_enabled:
        raise ForbiddenError("Photo search by selfie isn't turned on for this event.", code="ai_off")
    if guest.consent_at is None:
        raise ForbiddenError("Agree to the photo search first.", code="consent_required")
    await rate_limit.hit(f"guest-find-more:{guest.id}", limit=10, window_seconds=3600)
    return schemas.FindMoreOut(added=await service.find_more(db, guest, gallery.order_id))


async def guest_photos(
    db: AsyncSession, gallery: Gallery, studio: Studio, guest: Guest
) -> schemas.GuestPhotos:
    rows = (
        await db.execute(
            select(GuestMatch, Photo)
            .join(Photo, Photo.id == GuestMatch.photo_id)
            .join(Folder, Folder.id == Photo.folder_id)
            .where(
                GuestMatch.guest_id == guest.id,
                GuestMatch.rejected.is_(False),
                Photo.order_id == gallery.order_id,
                *service.GUEST_PHOTO_FILTER,
            )
            .order_by(GuestMatch.score.desc())
        )
    ).all()
    wm = spec_for(studio) if gallery.watermark else None
    # Download quality: guests get at most the size the studio chose (social 1080 px or high 2048 px).
    download_width = None if "web" in growth.guest_sizes(gallery) else SOCIAL_EDGE

    def item(m: GuestMatch, p: Photo) -> schemas.GuestPhoto:
        name = p.original_filename.rsplit(".", 1)[0] + ".webp"
        return schemas.GuestPhoto(
            id=p.id,
            thumb_url=image_url(p.thumb_key, watermark=wm),
            display_url=image_url(p.display_key, watermark=wm),
            screen_url=image_url(p.display_key, watermark=wm, width=SCREEN_EDGE),
            download_url=image_url(p.display_key, watermark=wm, download=name, width=download_width)
            if gallery.guest_downloads
            else None,
            confirmed=m.confirmed,
            width=p.width,
            height=p.height,
        )

    return schemas.GuestPhotos(
        yours=[item(m, p) for m, p in rows if m.tier == "sure" or m.confirmed],
        maybe=[item(m, p) for m, p in rows if m.tier == "maybe" and not m.confirmed],
    )


async def send_to_whatsapp(
    db: AsyncSession, gallery: Gallery, studio: Studio, guest: Guest, guest_code: str
) -> None:
    if not guest.phone:
        raise UnprocessableError("Sign in with WhatsApp to get photos there.", code="no_phone")
    if guest.delivered_at is not None:
        return  # once per guest: the link doesn't change, and each send is a paid template
    await rate_limit.hit(f"guest-wa:{guest.id}", limit=3, window_seconds=86_400)
    link = f"{get_settings().frontend_url}/guest/{guest_code}"
    await send(
        "whatsapp",
        guest.phone,
        "guest_photos",
        [guest.name or "there", gallery.title, link],
        studio_id=studio.id,
    )
    guest.delivered_at = _now()
    await db.commit()


async def forget(db: AsyncSession, guest: Guest) -> None:
    """Deletes this guest's account and matches (DPDP: right to erasure)."""
    await db.execute(delete(Guest).where(Guest.id == guest.id))
    await db.commit()


# --- studio: people view and QR poster -----------------------------------------------------------


async def guest_contacts(
    db: AsyncSession, studio: StudioContext, order_id: uuid.UUID
) -> list[schemas.GuestContact]:
    """Guests of this event who left a name, number or email, newest first (contact details need
    the clients permission, like every other contact list)."""
    gallery = await get_or_create(db, studio, order_id)
    studio.require(Capability.CLIENTS_READ)
    rows = await db.scalars(
        select(Guest)
        .where(
            Guest.gallery_id == gallery.id,
            (Guest.name.is_not(None))
            | (Guest.phone.is_not(None))
            | (Guest.contact_phone.is_not(None))
            | (Guest.email.is_not(None)),
        )
        .order_by(Guest.created_at.desc())
        .limit(2000)
    )
    return [
        schemas.GuestContact(
            id=g.id,
            name=g.name,
            mobile=g.phone or g.contact_phone,
            mobile_verified=g.phone is not None,
            email=g.email,
            may_contact=g.may_contact,
            joined_at=g.created_at,
        )
        for g in rows
    ]


async def people_for_order(db: AsyncSession, order_id: uuid.UUID) -> list[schemas.PersonOut]:
    rows = (
        await db.execute(
            select(Person, Face, Photo)
            .outerjoin(Face, Face.id == Person.cover_face_id)
            .outerjoin(Photo, Photo.id == Face.photo_id)
            .where(Person.order_id == order_id)
            .order_by(Person.is_vip.desc(), Person.photo_count.desc())
            .limit(200)
        )
    ).all()
    return [
        schemas.PersonOut(
            id=p.id,
            name=p.name,
            is_vip=p.is_vip,
            photo_count=p.photo_count,
            # the face is a small part of the photo: crop it from the 2048 px copy, not the 400 px thumb
            cover_url=image_url(photo.display_key or photo.thumb_key) if photo else None,
            cover_box=face.box if face else None,
        )
        for p, face, photo in rows
    ]


async def list_people(
    db: AsyncSession, studio: StudioContext, order_id: uuid.UUID, *, refresh: bool = False
) -> list[schemas.PersonOut]:
    gallery = await get_or_create(db, studio, order_id)
    if refresh:
        await service.recluster(db, gallery.order_id)
    return await people_for_order(db, gallery.order_id)


async def name_person(
    db: AsyncSession, studio: StudioContext, order_id: uuid.UUID, person_id: uuid.UUID, data: schemas.PersonIn
) -> None:
    gallery = await get_or_create(db, studio, order_id)
    person = await db.scalar(
        select(Person).where(Person.id == person_id, Person.order_id == gallery.order_id)
    )
    if person is None:
        raise NotFoundError("Person not found.")
    if "name" in data.model_fields_set:
        person.name = data.name or None
    if data.is_vip is not None:
        person.is_vip = data.is_vip
    audit.record(
        db,
        "person.updated",
        actor_user_id=studio.user.id,
        studio_id=studio.studio_id,
        entity_type="person",
        entity_id=person.id,
        data={"fields": sorted(data.model_fields_set)},
    )
    await db.commit()


async def qr_svg(db: AsyncSession, studio: StudioContext, order_id: uuid.UUID, target: str) -> bytes:
    studio.require(Capability.MEDIA_MANAGE)
    gallery = await get_or_create(db, studio, order_id)
    base = get_settings().frontend_url
    link = f"{base}/guest/{gallery.guest_code}" if target == "guest" else f"{base}/g/{gallery.code}"
    buffer = io.BytesIO()
    segno.make(link, error="m").save(buffer, kind="svg", scale=8, border=2, dark="#292421")
    return buffer.getvalue()


def _indexing(order_id: uuid.UUID | InstrumentedAttribute[uuid.UUID]) -> ColumnElement[bool]:
    return (
        (Photo.order_id == order_id)
        & Photo.status.in_([PhotoStatus.PROCESSING, PhotoStatus.READY])
        & Photo.faces_status.in_(["pending", "off", "waiting"])
    )


async def indexing_pending(db: AsyncSession, gallery: Gallery) -> bool:
    if not gallery.ai_enabled:
        return False
    pending = select(Photo.id).where(_indexing(gallery.order_id)).exists()
    return bool(await db.scalar(select(pending)))


async def send_ready_emails(db: AsyncSession) -> int:
    pending = select(Photo.id).where(_indexing(Gallery.order_id)).correlate(Gallery).exists()
    indexed = (
        select(Photo.id)
        .where(Photo.order_id == Gallery.order_id, Photo.faces_status == "done")
        .correlate(Gallery)
        .exists()
    )
    rows = (
        await db.execute(
            select(Guest, Gallery)
            .join(Gallery, Guest.gallery_id == Gallery.id)
            .where(
                Guest.ready_email.is_not(None),
                Gallery.published.is_(True),
                Gallery.ai_enabled.is_(True),
                Gallery.expires_at > _now(),
                indexed,
                ~pending,
            )
            .order_by(Guest.id)
            .limit(200)
            .with_for_update(of=Guest, skip_locked=True)
        )
    ).all()
    for guest, gallery in rows:
        assert guest.ready_email
        await send(
            "email",
            guest.ready_email,
            "Photos from this event are ready to search. Open your guest link to find yours: {}",
            [f"{get_settings().frontend_url.rstrip('/')}/guest/{gallery.guest_code}"],
            studio_id=gallery.studio_id,
            subject="Your event photos are ready to search",
        )
        guest.ready_email = None
    await db.commit()
    return len(rows)
