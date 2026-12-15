"""The studio's public page and its enquiry form.

A studio gets one page at /p/<slug>: about, the price-list lines it chooses (prices optional),
photos it uploads, reviews it collected, and an Enquire form. Every share link carries a channel
(`via`: instagram, whatsapp, qr…) so the funnel can show which channel brings enquiries. The form
can show which dates are already full (only dates, never whose event), and refuses a full date.
The page is off until the studio publishes it; an unpublished page is a plain 404.
"""

import io
import re
import secrets
import uuid
from datetime import date, datetime, time, timedelta
from typing import Annotated, Literal

import segno
from pydantic import BaseModel, Field, StringConstraints, field_validator
from sqlalchemy import Date, cast, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import rate_limit
from app.core.config import get_settings
from app.core.errors import ConflictError, NotFoundError, RateLimitedError, UnprocessableError
from app.core.permissions import Capability
from app.features.audit import service as audit
from app.features.billing.models import Quotation, QuotationVersion
from app.features.bookings.models import CLOSED_STATUSES, EventFunction, Order, OrderStatus
from app.features.crm import service as crm
from app.features.crm.models import Lead
from app.features.packages.models import StudioService
from app.features.profile.models import ProfileVisit, StudioProfile
from app.features.studios.branding import hides_slate
from app.features.studios.dependencies import StudioContext
from app.features.studios.models import Studio
from app.integrations.storage import get_storage, sniff_image

Via = Literal["direct", "instagram", "facebook", "whatsapp", "google", "website", "qr", "embed", "other"]
VIAS: tuple[str, ...] = Via.__args__  # type: ignore[attr-defined]
SLUG = r"^[a-z0-9](?:[a-z0-9-]{1,38}[a-z0-9])$"
PHOTO_MAX_BYTES = 5 * 1024 * 1024
AVAILABILITY_DAYS = 540
Short = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)]


# --- schemas -------------------------------------------------------------------------------


class PagePhoto(BaseModel):
    key: Annotated[str, StringConstraints(max_length=300)]
    caption: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] | None = None


class PagePhotoOut(PagePhoto):
    url: str


class PageReview(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    event: Short | None = None
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=600)]
    rating: Annotated[int, Field(ge=1, le=5)] | None = None


HHMM = Annotated[str, StringConstraints(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")]


class TimeSlot(BaseModel):
    id: Annotated[str, StringConstraints(pattern=r"^[a-z0-9-]{1,20}$")]
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
    start: HHMM
    end: HHMM
    capacity: Annotated[int, Field(ge=1, le=20)] = 1


class StudioPageIn(BaseModel):
    slug: Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, pattern=SLUG)]
    published: bool = False
    headline: Short | None = None
    about: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] | None = None
    service_area: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = None
    service_ids: Annotated[list[uuid.UUID], Field(max_length=30)] = []
    show_prices: bool = False
    show_availability: bool = True
    daily_capacity: Annotated[int, Field(ge=1, le=20)] = 1
    slots: Annotated[list[TimeSlot], Field(max_length=8)] = []
    photos: Annotated[list[PagePhoto], Field(max_length=12)] = []
    reviews: Annotated[list[PageReview], Field(max_length=12)] = []


class StudioPageOut(BaseModel):
    slug: str
    url: str
    published: bool
    headline: str | None
    about: str | None
    service_area: str | None
    service_ids: list[uuid.UUID]
    show_prices: bool
    show_availability: bool
    daily_capacity: int
    slots: list[TimeSlot]
    photos: list[PagePhotoOut]
    reviews: list[PageReview]


class PagePhotoUploadIn(BaseModel):
    content_type: Literal["image/jpeg", "image/png", "image/webp"]
    size_bytes: Annotated[int, Field(gt=0, le=PHOTO_MAX_BYTES)]


class PagePhotoTicket(BaseModel):
    key: str
    upload_url: str
    method: str
    headers: dict[str, str]
    expires_in: int


class PageService(BaseModel):
    id: uuid.UUID
    name: str
    kind: str
    price_paise: int | None
    unit: str | None


class PagePublicPhoto(BaseModel):
    url: str
    caption: str | None


class PublicStudioPage(BaseModel):
    white_label: bool = Field(default=False, description="The studio hides Studio Slate on client pages")
    slug: str
    studio_name: str
    logo_url: str | None
    brand_color: str | None
    country: str
    headline: str | None
    about: str | None
    service_area: str | None
    city: str | None
    phone: str | None
    whatsapp: str | None
    email: str | None
    website: str | None
    instagram: str | None
    facebook: str | None
    youtube: str | None
    google_review_url: str | None
    services: list[PageService]
    photos: list[PagePublicPhoto]
    reviews: list[PageReview]
    busy_dates: list[date] = Field(description="Dates already full; empty when the studio hides availability")
    slots: list[TimeSlot] = Field(default_factory=list)
    slot_busy: dict[date, list[str]] = Field(
        default_factory=dict, description="Dates where some slots (by id) are taken but not all"
    )


class PageEnquiryIn(crm.EnquiryIn):
    service: Short | None = None
    slot_id: Annotated[str, StringConstraints(max_length=20)] | None = None
    via: Via = "direct"
    consent: bool = Field(description="The visitor agreed the studio may contact them about this enquiry")

    @field_validator("consent")
    @classmethod
    def _consented(cls, v: bool) -> bool:
        if not v:
            raise ValueError("Please agree that the studio may contact you.")
        return v


class PageTrackIn(BaseModel):
    via: Via = "direct"
    kind: Literal["open", "start"]


class EnquiryFunnelRow(BaseModel):
    via: str
    opens: int
    starts: int
    enquiries: int
    clients: int = Field(description="Enquiries turned into clients")
    quoted: int = 0
    booked: int = Field(description="Of those, clients with a booking made after the enquiry")


class EnquiryFunnel(BaseModel):
    start: date
    end: date
    rows: list[EnquiryFunnelRow]


# --- studio side ---------------------------------------------------------------------------


def _url(slug: str) -> str:
    return f"{get_settings().frontend_url}/p/{slug}"


def _prefix(studio_id: uuid.UUID) -> str:
    return f"studios/{studio_id}/profile/"


def _slugify(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:32].strip("-")
    return base if len(base) >= 3 else f"studio-{base}".strip("-")


async def _ensure(db: AsyncSession, studio: Studio) -> StudioProfile:
    profile = await db.get(StudioProfile, studio.id)
    if profile is not None:
        return profile
    slug = _slugify(studio.name)
    while await db.scalar(select(StudioProfile.studio_id).where(StudioProfile.slug == slug)):
        slug = f"{_slugify(studio.name)[:33]}-{secrets.token_hex(3)}"
    profile = StudioProfile(studio_id=studio.id, slug=slug)
    db.add(profile)
    await db.flush()
    return profile


def _photo_url(key: str) -> str:
    return get_storage().presign_download(key, 3600)


def _out(p: StudioProfile) -> StudioPageOut:
    return StudioPageOut(
        slug=p.slug,
        url=_url(p.slug),
        published=p.published,
        headline=p.headline,
        about=p.about,
        service_area=p.service_area,
        service_ids=[uuid.UUID(i) for i in p.service_ids],
        show_prices=p.show_prices,
        show_availability=p.show_availability,
        daily_capacity=p.daily_capacity,
        slots=[TimeSlot.model_validate(x) for x in p.slots],
        photos=[
            PagePhotoOut(key=str(ph["key"]), caption=ph.get("caption"), url=_photo_url(str(ph["key"])))
            for ph in p.photos
        ],
        reviews=[PageReview.model_validate(r) for r in p.reviews],
    )


async def get_profile(db: AsyncSession, ctx: StudioContext) -> StudioPageOut:
    ctx.require(Capability.CLIENTS_READ)
    studio = await db.get_one(Studio, ctx.studio_id)
    profile = await _ensure(db, studio)
    await db.commit()
    return _out(profile)


def photo_upload(ctx: StudioContext, data: PagePhotoUploadIn) -> PagePhotoTicket:
    ctx.require(Capability.STUDIO_MANAGE)
    ext = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}[data.content_type]
    key = f"{_prefix(ctx.studio_id)}{uuid.uuid4().hex}.{ext}"
    signed = get_storage().presign_upload(key, data.content_type, PHOTO_MAX_BYTES)
    return PagePhotoTicket(
        key=key,
        upload_url=signed.url,
        method=signed.method,
        headers=signed.headers,
        expires_in=signed.expires_in,
    )


async def _check_new_photo(studio_id: uuid.UUID, key: str) -> None:
    if not key.startswith(_prefix(studio_id)) or "/" in key[len(_prefix(studio_id)) :]:
        raise UnprocessableError("That photo wasn't uploaded here.", code="invalid_upload")
    storage = get_storage()
    info = await storage.head(key)
    if info is None:
        raise UnprocessableError("A photo didn't finish uploading. Add it again.", code="invalid_upload")
    if info.size > PHOTO_MAX_BYTES or sniff_image(await storage.read_prefix(key, 16)) is None:
        await storage.delete(key)
        raise UnprocessableError("Photos must be JPG, PNG or WebP under 5 MB.", code="invalid_upload")


async def save_profile(db: AsyncSession, ctx: StudioContext, data: StudioPageIn) -> StudioPageOut:
    ctx.require(Capability.STUDIO_MANAGE)
    studio = await db.get_one(Studio, ctx.studio_id)
    profile = await _ensure(db, studio)
    if data.slug != profile.slug and await db.scalar(
        select(StudioProfile.studio_id).where(StudioProfile.slug == data.slug)
    ):
        raise ConflictError("That page address is taken. Try another.", code="slug_taken")
    wanted = list(dict.fromkeys(data.service_ids))
    if wanted:
        found = set(
            await db.scalars(
                select(StudioService.id).where(
                    StudioService.studio_id == ctx.studio_id,
                    StudioService.id.in_(wanted),
                    StudioService.archived.is_(False),
                )
            )
        )
        wanted = [i for i in wanted if i in found]
    old_keys = {str(ph["key"]) for ph in profile.photos}
    new_keys = [ph.key for ph in data.photos]
    if len(set(new_keys)) != len(new_keys):
        raise UnprocessableError("The same photo is in the list twice.", code="duplicate_photo")
    for key in new_keys:
        if key not in old_keys:
            await _check_new_photo(ctx.studio_id, key)
    removed = old_keys - set(new_keys)

    profile.slug = data.slug
    profile.published = data.published
    profile.headline = data.headline or None
    profile.about = data.about or None
    profile.service_area = data.service_area or None
    profile.service_ids = [str(i) for i in wanted]
    profile.show_prices = data.show_prices
    profile.show_availability = data.show_availability
    profile.daily_capacity = data.daily_capacity
    if len({s.id for s in data.slots}) != len(data.slots):
        raise UnprocessableError("Two time slots have the same id.", code="duplicate_slot")
    profile.slots = [s.model_dump() for s in data.slots]
    profile.photos = [{"key": ph.key, "caption": ph.caption or None} for ph in data.photos]
    profile.reviews = [r.model_dump() for r in data.reviews]
    audit.record(
        db,
        "studio.profile_saved",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="studio",
        entity_id=ctx.studio_id,
    )
    await db.commit()
    storage = get_storage()
    for key in removed:
        await storage.delete(key)
    return _out(profile)


async def qr_svg(db: AsyncSession, ctx: StudioContext) -> bytes:
    """A printable QR code for the page, tagged as the QR channel."""
    ctx.require(Capability.CLIENTS_READ)
    profile = await _ensure(db, await db.get_one(Studio, ctx.studio_id))
    await db.commit()
    buffer = io.BytesIO()
    segno.make(f"{_url(profile.slug)}?via=qr", error="m").save(
        buffer, kind="svg", scale=8, border=2, dark="#292421"
    )
    return buffer.getvalue()


async def funnel(db: AsyncSession, ctx: StudioContext, start: date, end: date) -> EnquiryFunnel:
    """Per channel: page opens, form starts, enquiries, clients made from them, and bookings."""
    ctx.require(Capability.CLIENTS_READ)
    if end < start:
        raise UnprocessableError("The end date is before the start date.", code="invalid_range")
    rows: dict[str, EnquiryFunnelRow] = {}

    def row(via: str) -> EnquiryFunnelRow:
        return rows.setdefault(
            via, EnquiryFunnelRow(via=via, opens=0, starts=0, enquiries=0, clients=0, booked=0)
        )

    for via, opens, starts in await db.execute(
        select(ProfileVisit.via, func.sum(ProfileVisit.opens), func.sum(ProfileVisit.starts))
        .where(ProfileVisit.studio_id == ctx.studio_id, ProfileVisit.day.between(start, end))
        .group_by(ProfileVisit.via)
    ):
        r = row(via)
        r.opens, r.starts = int(opens or 0), int(starts or 0)

    booked = (
        select(Order.id)
        .where(
            Order.studio_id == Lead.studio_id,
            Order.client_id == Lead.client_id,
            Order.status.in_((OrderStatus.CONFIRMED, OrderStatus.COMPLETED)),
            Order.created_at >= Lead.created_at,
        )
        .exists()
    )
    quoted = (
        select(Quotation.id)
        .join(QuotationVersion, QuotationVersion.quotation_id == Quotation.id)
        .where(
            Quotation.studio_id == Lead.studio_id,
            Quotation.client_id == Lead.client_id,
            QuotationVersion.sent_at >= Lead.created_at,
        )
        .exists()
    )
    day = cast(func.timezone("Asia/Kolkata", Lead.created_at), Date)
    for channel, enquiries, clients, quotations, bookings in await db.execute(
        select(
            Lead.source_ref,
            func.count(),
            func.count(Lead.client_id),
            func.count().filter(quoted),
            func.count().filter(booked),
        )
        .where(Lead.studio_id == ctx.studio_id, Lead.source == "profile", day.between(start, end))
        .group_by(Lead.source_ref)
    ):
        r = row(channel or "direct")
        r.enquiries += int(enquiries)
        r.clients += int(clients)
        r.quoted += int(quotations)
        r.booked += int(bookings)
    order = {v: i for i, v in enumerate(VIAS)}
    return EnquiryFunnel(start=start, end=end, rows=sorted(rows.values(), key=lambda r: order.get(r.via, 99)))


# --- public --------------------------------------------------------------------------------


async def _published(db: AsyncSession, slug: str) -> tuple[StudioProfile, Studio]:
    await rate_limit.guard_lookups("profile")
    found = (
        await db.execute(
            select(StudioProfile, Studio)
            .join(Studio, Studio.id == StudioProfile.studio_id)
            .where(StudioProfile.slug == slug.lower(), StudioProfile.published.is_(True))
        )
    ).first()
    if found is None or found[1].suspended_at is not None:
        await rate_limit.count_miss("profile")
        raise NotFoundError("This studio website isn't available.", code="profile_not_found")
    return found[0], found[1]


def _minutes(t: str | time) -> int:
    if isinstance(t, time):
        return t.hour * 60 + t.minute
    h, m = t.split(":")
    return int(h) * 60 + int(m)


def _span(start: int, end: int) -> tuple[int, int]:
    """A time range in minutes from midnight; an end at or before the start runs past midnight."""
    return (start, end if end > start else end + 24 * 60)


def _overlaps(a: tuple[int, int], b: tuple[int, int]) -> bool:
    return a[0] < b[1] and b[0] < a[1]


class Availability(BaseModel):
    full: list[date]
    partial: dict[date, list[str]]


async def availability(
    db: AsyncSession, studio_id: uuid.UUID, capacity: int, slots: list[TimeSlot], today: date
) -> Availability:
    """Which dates are full and, with time slots, which slots are taken on part-booked dates.

    Open bookings (queries included) count. A function without a start time takes the whole day; one
    without an end time is taken as four hours. Without slots a date is full at the daily capacity.
    """
    rows = await db.execute(
        select(
            EventFunction.event_date, EventFunction.order_id, EventFunction.start_time, EventFunction.end_time
        )
        .join(Order, Order.id == EventFunction.order_id)
        .where(
            EventFunction.studio_id == studio_id,
            EventFunction.event_date.between(today, today + timedelta(days=AVAILABILITY_DAYS)),
            Order.status.not_in(CLOSED_STATUSES),
        )
    )
    by_day: dict[date, list[tuple[uuid.UUID, tuple[int, int] | None]]] = {}
    for day, order_id, start, end in rows:
        if day is None:
            continue
        span = None
        if start is not None:
            s = _minutes(start)
            span = _span(s, _minutes(end) if end is not None else s + 240)
        by_day.setdefault(day, []).append((order_id, span))
    full: list[date] = []
    partial: dict[date, list[str]] = {}
    for day in sorted(by_day):
        items = by_day[day]
        if not slots:
            if len({o for o, _ in items}) >= capacity:
                full.append(day)
            continue
        taken = []
        for slot in slots:
            window = _span(_minutes(slot.start), _minutes(slot.end))
            orders = {o for o, span in items if span is None or _overlaps(span, window)}
            if len(orders) >= slot.capacity:
                taken.append(slot.id)
        if len(taken) == len(slots):
            full.append(day)
        elif taken:
            partial[day] = taken
    return Availability(full=full, partial=partial)


async def busy_dates(db: AsyncSession, studio_id: uuid.UUID, capacity: int, today: date) -> list[date]:
    """Dates whose open bookings (queries included) already reach the studio's daily capacity."""
    return (await availability(db, studio_id, capacity, [], today)).full


def _today(studio: Studio) -> date:
    from zoneinfo import ZoneInfo

    return datetime.now(ZoneInfo(studio.timezone)).date()


async def public_profile(db: AsyncSession, slug: str) -> PublicStudioPage:
    profile, studio = await _published(db, slug)
    ids = [uuid.UUID(i) for i in profile.service_ids]
    by_id = (
        {
            s.id: s
            for s in await db.scalars(
                select(StudioService).where(
                    StudioService.studio_id == studio.id,
                    StudioService.id.in_(ids),
                    StudioService.archived.is_(False),
                )
            )
        }
        if ids
        else {}
    )
    storage = get_storage()
    slots = [TimeSlot.model_validate(x) for x in profile.slots]
    avail = (
        await availability(db, studio.id, profile.daily_capacity, slots, _today(studio))
        if profile.show_availability
        else Availability(full=[], partial={})
    )
    return PublicStudioPage(
        slug=profile.slug,
        studio_name=studio.name,
        white_label=await hides_slate(db, studio),
        logo_url=storage.presign_download(studio.logo_key, 3600) if studio.logo_key else None,
        brand_color=studio.brand_color,
        country=studio.country,
        headline=profile.headline,
        about=profile.about,
        service_area=profile.service_area,
        city=studio.city,
        phone=studio.phone,
        whatsapp=studio.whatsapp,
        email=studio.email,
        website=studio.website,
        instagram=studio.instagram,
        facebook=studio.facebook,
        youtube=studio.youtube,
        google_review_url=studio.google_review_url,
        services=[
            PageService(
                id=s.id,
                name=s.name,
                kind=s.kind,
                price_paise=s.price_paise if profile.show_prices else None,
                unit=s.unit,
            )
            for i in ids
            if (s := by_id.get(i)) is not None
        ],
        photos=[
            PagePublicPhoto(url=storage.presign_download(str(ph["key"]), 3600), caption=ph.get("caption"))
            for ph in profile.photos
        ],
        reviews=[PageReview.model_validate(r) for r in profile.reviews],
        busy_dates=avail.full,
        slots=slots,
        slot_busy=avail.partial,
    )


async def track(db: AsyncSession, slug: str, data: PageTrackIn, ip: str) -> None:
    """Counts a page open or a form start for the funnel. Over the per-IP limit it quietly does nothing."""
    profile, studio = await _published(db, slug)
    try:
        await rate_limit.hit(
            f"profile-track:{profile.studio_id}:{data.kind}:{ip}", limit=30, window_seconds=3600
        )
    except RateLimitedError:
        return
    stmt = insert(ProfileVisit).values(
        studio_id=profile.studio_id,
        day=_today(studio),
        via=data.via,
        opens=1 if data.kind == "open" else 0,
        starts=1 if data.kind == "start" else 0,
    )
    column = ProfileVisit.opens if data.kind == "open" else ProfileVisit.starts
    await db.execute(
        stmt.on_conflict_do_update(
            index_elements=[ProfileVisit.studio_id, ProfileVisit.day, ProfileVisit.via],
            set_={column.key: column + 1},
        )
    )
    await db.commit()


async def enquire(db: AsyncSession, slug: str, data: PageEnquiryIn, ip: str) -> None:
    profile, studio = await _published(db, slug)
    slots = [TimeSlot.model_validate(x) for x in profile.slots]
    slot = next((s for s in slots if s.id == data.slot_id), None)
    if data.slot_id and slot is None:
        raise UnprocessableError("That time slot isn't offered.", code="slot_not_offered")
    if data.event_date is not None:
        today = _today(studio)
        if data.event_date < today:
            raise UnprocessableError("Choose a date from today on.", code="date_in_past")
        if profile.show_availability:
            avail = await availability(db, studio.id, profile.daily_capacity, slots, data.event_date)
            if data.event_date in avail.full:
                raise ConflictError(
                    "That date is already booked. Choose another date or message the studio.",
                    code="date_booked",
                )
            if slot is not None and slot.id in avail.partial.get(data.event_date, []):
                raise ConflictError(
                    f"{slot.name} is already booked that day. Choose another time.", code="slot_booked"
                )
    label = f"{slot.name} {slot.start}-{slot.end}" if slot else None
    await crm.record_enquiry(db, studio, data, "profile", data.via, ip, service=data.service, slot=label)
