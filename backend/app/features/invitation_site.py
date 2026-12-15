"""Studio-owned invitation websites and guest replies."""

import asyncio
import uuid
from datetime import UTC, date, datetime, time, timedelta, timezone
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, File, Query, UploadFile
from fastapi.responses import RedirectResponse
from PIL import Image
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import ForeignKey, Select, select
from sqlalchemy.dialects.postgresql import JSONB, insert
from sqlalchemy.orm import Mapped, mapped_column

from app.core import rate_limit
from app.core.errors import ConflictError, NotFoundError, PayloadTooLargeError, UnprocessableError
from app.core.permissions import Capability
from app.database.base import Base
from app.features.auth.dependencies import DbSession
from app.features.bookings.models import Order
from app.features.gallery.images import image_url
from app.features.media.models import Photo, PhotoStatus
from app.features.media.processing import render_copies
from app.features.studios.dependencies import CurrentStudio
from app.integrations.storage import get_storage, sniff_image

router = APIRouter(prefix="/invitation-sites", tags=["invitation websites"])


class InvitationSite(Base):
    __tablename__ = "invitation_sites"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"), index=True)
    design: Mapped[dict[str, Any]] = mapped_column(JSONB)


class InvitationReply(Base):
    __tablename__ = "invitation_replies"
    site_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("invitation_sites.id", ondelete="CASCADE"), primary_key=True
    )
    guest_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    name: Mapped[str]
    attendance: Mapped[str]
    party: Mapped[int]
    note: Mapped[str]
    events: Mapped[list[str]] = mapped_column(JSONB, default=list)
    dietary: Mapped[str] = mapped_column(default="")


MapLink = Annotated[str, Field(max_length=500, pattern=r"^(?:https://[^\s]+)?$")]


class InvitationScheduleItemIn(BaseModel):
    name: str = Field(max_length=60)
    date: str = Field(max_length=16)
    venue: str = Field(max_length=120)
    address: str = Field(default="", max_length=180)
    dress: str = Field(default="", max_length=80)
    mapUrl: MapLink | None = None


class SitePersonIn(BaseModel):
    name: str = Field(default="", max_length=60)
    parents: str = Field(default="", max_length=140)
    intro: str = Field(default="", max_length=240)


class ContactIn(BaseModel):
    name: str = Field(max_length=60)
    phone: str = Field(max_length=20, pattern=r"^\+?[0-9 ]{0,19}$")


PhotoLink = Annotated[
    str, Field(max_length=500, pattern=r"^(?:https://[^\s]+|(?:gallery|upload):[0-9a-f-]{36})?$")
]
MAX_UPLOAD_BYTES = 8 * 1024 * 1024
SECTION_PHOTO_LIMIT = 12
SITE_PHOTO_LIMIT = 36
SectionId = Annotated[str, Field(pattern=r"^[a-z0-9]{1,12}$")]
SectionTitle = Annotated[str, Field(max_length=80)]


class TextSectionIn(BaseModel):
    id: SectionId
    kind: Literal["text"]
    title: SectionTitle = ""
    body: str = Field(default="", max_length=1500)


class PhotosSectionIn(BaseModel):
    id: SectionId
    kind: Literal["photos"]
    title: SectionTitle = ""
    layout: Literal["grid", "stack"] = "grid"
    photos: list[PhotoLink] = Field(default_factory=list, max_length=SECTION_PHOTO_LIMIT)


class BlockSectionIn(BaseModel):
    """A section filled from the invitation's own details: the schedule, the venue or a countdown."""

    id: SectionId
    kind: Literal["schedule", "venue", "countdown"]
    title: SectionTitle = ""


class RsvpSectionIn(BaseModel):
    id: SectionId
    kind: Literal["rsvp"]
    title: SectionTitle = ""
    askParty: bool = True
    askNote: bool = True
    deadline: str = Field(default="", pattern=r"^(?:\d{4}-\d{2}-\d{2})?$")


SectionIn = Annotated[
    TextSectionIn | PhotosSectionIn | BlockSectionIn | RsvpSectionIn, Field(discriminator="kind")
]
SINGLE_KINDS = ("schedule", "venue", "countdown", "rsvp")
IST = timezone(timedelta(hours=5, minutes=30))


class DesignIn(BaseModel):
    # 0-109 are the card designs; 110-119 are the full-website signature designs.
    template: int = Field(ge=0, le=119)
    names: str = Field(min_length=1, max_length=100, pattern=r"\S")
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2})?$")
    venue: str = Field(max_length=120)
    address: str = Field(max_length=180)
    mapUrl: MapLink | None = None
    note: str = Field(max_length=400)
    phone: str = Field(max_length=20)
    bookingId: uuid.UUID | None = None
    coverPhoto: PhotoLink = ""
    photos: list[PhotoLink] = Field(default_factory=list, max_length=12)
    schedule: list[InvitationScheduleItemIn] = Field(max_length=8)
    bride: SitePersonIn = Field(default_factory=SitePersonIn)
    groom: SitePersonIn = Field(default_factory=SitePersonIn)
    story: str = Field(default="", max_length=1500)
    travel: str = Field(default="", max_length=800)
    family: str = Field(default="", max_length=140)
    hashtag: str = Field(default="", max_length=40)
    contacts: list[ContactIn] = Field(default_factory=list, max_length=2)
    # Absent on invitations published before sections: those keep their fixed layout and RSVP.
    sections: list[SectionIn] | None = Field(default=None, max_length=12)

    @model_validator(mode="after")
    def check_sections(self) -> DesignIn:
        sections = self.sections or []
        kinds: list[str] = [section.kind for section in sections]
        if any(kinds.count(kind) > 1 for kind in SINGLE_KINDS):
            raise ValueError("The schedule, venue, countdown and RSVP form can each appear once.")
        if len({section.id for section in sections}) != len(sections):
            raise ValueError("Every section needs its own id.")
        if len(photo_refs(self.model_dump(mode="json"))) > SITE_PHOTO_LIMIT:
            raise ValueError(f"An invitation can show up to {SITE_PHOTO_LIMIT} photos.")
        return self


class SiteIn(BaseModel):
    design: DesignIn


def photo_refs(design: dict[str, Any]) -> set[str]:
    """Every photo the invitation shows: the cover, legacy photos and each photo section's."""
    refs = {design.get("coverPhoto") or "", *design.get("photos", [])}
    for section in design.get("sections") or []:
        if section.get("kind") == "photos":
            refs.update(section.get("photos", []))
    refs.discard("")
    return refs


def rsvp_section(design: dict[str, Any]) -> dict[str, Any] | None:
    """The RSVP settings; invitations from before sections always took replies."""
    sections = design.get("sections")
    if sections is None:
        return {"kind": "rsvp"}
    return next((s for s in sections if s.get("kind") == "rsvp"), None)


def replies_closed(rsvp: dict[str, Any], now: datetime | None = None) -> bool:
    deadline = rsvp.get("deadline")
    if not deadline:
        return False
    # Replies stay open to the end of the reply-by day in India.
    end = datetime.combine(date.fromisoformat(deadline) + timedelta(days=1), time(), IST)
    return (now or datetime.now(UTC)) >= end


class ReplyIn(BaseModel):
    guest_id: uuid.UUID
    name: str = Field(min_length=1, max_length=80, pattern=r"\S")
    attendance: Literal["Coming", "Maybe", "Can't come"]
    party: int = Field(ge=0, le=25)
    note: str = Field(max_length=200)
    events: list[Annotated[str, Field(max_length=60)]] = Field(default_factory=list, max_length=8)
    dietary: Literal["", "Vegetarian", "Jain", "Vegan", "Non-vegetarian"] = ""


async def booking_owned(db: DbSession, studio_id: uuid.UUID, booking_id: uuid.UUID) -> None:
    if await db.scalar(select(Order.id).where(Order.id == booking_id, Order.studio_id == studio_id)) is None:
        raise NotFoundError("Booking not found.")


def ready_photos(studio_id: uuid.UUID, booking_id: uuid.UUID) -> Select[Photo]:
    return select(Photo).where(
        Photo.studio_id == studio_id,
        Photo.order_id == booking_id,
        Photo.status == PhotoStatus.READY,
        Photo.display_key.is_not(None),
    )


def upload_key(studio_id: uuid.UUID, photo_id: uuid.UUID) -> str:
    return f"invitation-photos/{studio_id}/{photo_id}.webp"


async def photo_key(db: DbSession, studio_id: uuid.UUID, booking_id: uuid.UUID | None, ref: str) -> str:
    kind, _, photo_id = ref.partition(":")
    try:
        parsed = uuid.UUID(photo_id)
    except ValueError as exc:
        raise NotFoundError("Invitation photo not found.") from exc
    if kind == "gallery" and booking_id:
        photo = await db.scalar(ready_photos(studio_id, booking_id).where(Photo.id == parsed))
        if photo and photo.display_key:
            return photo.display_key
    if kind == "upload":
        key = upload_key(studio_id, parsed)
        if await get_storage().head(key):
            return key
    raise NotFoundError("Invitation photo not found.")


async def validate_design(db: DbSession, studio_id: uuid.UUID, design: DesignIn) -> None:
    if design.bookingId:
        await booking_owned(db, studio_id, design.bookingId)
    for ref in photo_refs(design.model_dump(mode="json")):
        if ref.startswith(("gallery:", "upload:")):
            await photo_key(db, studio_id, design.bookingId, ref)


@router.get("/booking-photos/{booking_id}")
async def booking_photos(
    booking_id: uuid.UUID, studio: CurrentStudio, db: DbSession, offset: Annotated[int, Query(ge=0)] = 0
) -> dict[str, Any]:
    studio.require(Capability.STUDIO_MANAGE)
    await booking_owned(db, studio.studio_id, booking_id)
    rows = list(
        await db.scalars(
            ready_photos(studio.studio_id, booking_id)
            .order_by(Photo.position, Photo.id)
            .offset(offset)
            .limit(25)
        )
    )
    return {
        "items": [
            {
                "ref": f"gallery:{p.id}",
                "name": p.original_filename,
                "url": image_url(p.thumb_key or p.display_key, width=320),
            }
            for p in rows[:24]
        ],
        "has_more": len(rows) > 24,
    }


@router.post("/photo-upload")
async def upload_photo(studio: CurrentStudio, file: Annotated[UploadFile, File()]) -> dict[str, str]:
    studio.require(Capability.STUDIO_MANAGE)
    raw = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(raw) > MAX_UPLOAD_BYTES:
        raise PayloadTooLargeError("Choose a photo under 8 MB.")
    if sniff_image(raw[:16]) is None:
        raise UnprocessableError("Choose a JPEG, PNG or WebP photo.")
    try:
        _, display, *_ = await asyncio.to_thread(render_copies, raw)
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        raise UnprocessableError("That photo could not be read.") from exc
    photo_id = uuid.uuid4()
    await get_storage().put(upload_key(studio.studio_id, photo_id), display, "image/webp")
    return {"ref": f"upload:{photo_id}"}


@router.get("/photo-preview/{ref}")
async def preview_photo(
    ref: str, studio: CurrentStudio, db: DbSession, booking_id: uuid.UUID | None = None
) -> RedirectResponse:
    studio.require(Capability.STUDIO_MANAGE)
    key = await photo_key(db, studio.studio_id, booking_id, ref)
    return photo_redirect(key)


def photo_redirect(key: str) -> RedirectResponse:
    url = image_url(key, width=1440)
    assert url
    return RedirectResponse(url, headers={"Cache-Control": "private, no-store"})


@router.get(
    "/{site_id}/public/photo/{ref}",
    # A guest page loads up to 13 photos; this still stops scraping by brute force.
    dependencies=[Depends(rate_limit.ceiling_by_ip("invitation-photo", limit=600, window_seconds=600))],
)
async def public_photo(site_id: uuid.UUID, ref: str, db: DbSession) -> RedirectResponse:
    site = await db.get(InvitationSite, site_id)
    if site is None or ref not in photo_refs(site.design):
        raise NotFoundError("Invitation photo not found.")
    booking = site.design.get("bookingId")
    return photo_redirect(await photo_key(db, site.studio_id, uuid.UUID(booking) if booking else None, ref))


@router.get("")
async def list_sites(studio: CurrentStudio, db: DbSession) -> list[dict[str, Any]]:
    studio.require(Capability.STUDIO_MANAGE)
    rows = await db.scalars(select(InvitationSite).where(InvitationSite.studio_id == studio.studio_id))
    return [{"id": row.id, "design": row.design} for row in rows]


@router.post("")
async def publish(body: SiteIn, studio: CurrentStudio, db: DbSession) -> dict[str, Any]:
    studio.require(Capability.STUDIO_MANAGE)
    await validate_design(db, studio.studio_id, body.design)
    site = InvitationSite(
        id=uuid.uuid4(),
        studio_id=studio.studio_id,
        design=body.design.model_dump(mode="json", exclude_none=True),
    )
    db.add(site)
    await db.commit()
    return {"id": site.id}


async def owned_site(site_id: uuid.UUID, studio: CurrentStudio, db: DbSession) -> InvitationSite:
    studio.require(Capability.STUDIO_MANAGE)
    site = await db.get(InvitationSite, site_id)
    if site is None or site.studio_id != studio.studio_id:
        raise NotFoundError()
    return site


@router.put("/{site_id}")
async def update(site_id: uuid.UUID, body: SiteIn, studio: CurrentStudio, db: DbSession) -> dict[str, Any]:
    site = await owned_site(site_id, studio, db)
    await validate_design(db, studio.studio_id, body.design)
    site.design = body.design.model_dump(mode="json", exclude_none=True)
    await db.commit()
    return {"id": site_id}


@router.get("/{site_id}/replies")
async def replies(site_id: uuid.UUID, studio: CurrentStudio, db: DbSession) -> list[dict[str, Any]]:
    await owned_site(site_id, studio, db)
    rows = await db.scalars(select(InvitationReply).where(InvitationReply.site_id == site_id))
    return [
        {
            "name": r.name,
            "attendance": r.attendance,
            "party": r.party,
            "note": r.note,
            "events": r.events,
            "dietary": r.dietary,
        }
        for r in rows
    ]


@router.get(
    "/{site_id}/public",
    dependencies=[Depends(rate_limit.ceiling_by_ip("invitation-site", limit=300, window_seconds=600))],
)
async def public_site(site_id: uuid.UUID, db: DbSession) -> dict[str, Any]:
    site = await db.get(InvitationSite, site_id)
    if site is None:
        raise NotFoundError()
    return {key: value for key, value in site.design.items() if key != "bookingId"}


@router.post(
    "/{site_id}/public/reply",
    dependencies=[
        Depends(rate_limit.ceiling_by_ip("invitation-rsvp", limit=45, window_seconds=600)),
    ],
)
async def submit_reply(site_id: uuid.UUID, body: ReplyIn, db: DbSession) -> dict[str, Any]:
    site = await db.get(InvitationSite, site_id)
    if site is None:
        raise NotFoundError()
    rsvp = rsvp_section(site.design)
    if rsvp is None:
        raise NotFoundError("This invitation doesn't take replies.")
    if replies_closed(rsvp):
        raise ConflictError("Replies for this invitation have closed.", code="rsvp_closed")
    values = body.model_dump(exclude={"guest_id"})
    if body.attendance == "Can't come":
        values["party"] = 0
        values["events"] = []
    statement = insert(InvitationReply).values(site_id=site_id, guest_id=body.guest_id, **values)
    await db.execute(statement.on_conflict_do_update(index_elements=["site_id", "guest_id"], set_=values))
    await db.commit()
    return {"saved": True}
