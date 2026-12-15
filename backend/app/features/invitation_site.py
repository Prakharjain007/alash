"""Studio-owned invitation websites and guest replies."""

import uuid
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import ForeignKey, select
from sqlalchemy.dialects.postgresql import JSONB, insert
from sqlalchemy.orm import Mapped, mapped_column

from app.core import rate_limit
from app.core.errors import NotFoundError
from app.core.permissions import Capability
from app.database.base import Base
from app.features.auth.dependencies import DbSession
from app.features.studios.dependencies import CurrentStudio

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


class InvitationScheduleItemIn(BaseModel):
    name: str = Field(max_length=60)
    date: str = Field(max_length=16)
    venue: str = Field(max_length=120)
    address: str = Field(default="", max_length=180)
    dress: str = Field(default="", max_length=80)


class SitePersonIn(BaseModel):
    name: str = Field(default="", max_length=60)
    parents: str = Field(default="", max_length=140)
    intro: str = Field(default="", max_length=240)


class ContactIn(BaseModel):
    name: str = Field(max_length=60)
    phone: str = Field(max_length=20, pattern=r"^\+?[0-9 ]{0,19}$")


PhotoLink = Annotated[str, Field(max_length=500, pattern=r"^(?:https://[^\s]+)?$")]


class DesignIn(BaseModel):
    # 0-109 are the card designs; 110-119 are the full-website signature designs.
    template: int = Field(ge=0, le=119)
    names: str = Field(min_length=1, max_length=100, pattern=r"\S")
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$")
    venue: str = Field(max_length=120)
    address: str = Field(max_length=180)
    note: str = Field(max_length=400)
    phone: str = Field(max_length=20)
    coverPhoto: PhotoLink = ""
    photos: list[PhotoLink] = Field(default_factory=list, max_length=6)
    schedule: list[InvitationScheduleItemIn] = Field(max_length=8)
    bride: SitePersonIn = Field(default_factory=SitePersonIn)
    groom: SitePersonIn = Field(default_factory=SitePersonIn)
    story: str = Field(default="", max_length=1500)
    travel: str = Field(default="", max_length=800)
    family: str = Field(default="", max_length=140)
    hashtag: str = Field(default="", max_length=40)
    contacts: list[ContactIn] = Field(default_factory=list, max_length=2)


class SiteIn(BaseModel):
    design: DesignIn


class ReplyIn(BaseModel):
    guest_id: uuid.UUID
    name: str = Field(min_length=1, max_length=80, pattern=r"\S")
    attendance: Literal["Coming", "Maybe", "Can't come"]
    party: int = Field(ge=0, le=25)
    note: str = Field(max_length=200)
    events: list[Annotated[str, Field(max_length=60)]] = Field(default_factory=list, max_length=8)
    dietary: Literal["", "Vegetarian", "Jain", "Vegan", "Non-vegetarian"] = ""


@router.get("")
async def list_sites(studio: CurrentStudio, db: DbSession) -> list[dict[str, Any]]:
    studio.require(Capability.STUDIO_MANAGE)
    rows = await db.scalars(select(InvitationSite).where(InvitationSite.studio_id == studio.studio_id))
    return [{"id": row.id, "design": row.design} for row in rows]


@router.post("")
async def publish(body: SiteIn, studio: CurrentStudio, db: DbSession) -> dict[str, Any]:
    studio.require(Capability.STUDIO_MANAGE)
    site = InvitationSite(id=uuid.uuid4(), studio_id=studio.studio_id, design=body.design.model_dump())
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
    site.design = body.design.model_dump()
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


@router.get("/{site_id}/public")
async def public_site(site_id: uuid.UUID, db: DbSession) -> dict[str, Any]:
    site = await db.get(InvitationSite, site_id)
    if site is None:
        raise NotFoundError()
    return site.design


@router.post(
    "/{site_id}/public/reply",
    dependencies=[
        Depends(rate_limit.ceiling_by_ip("invitation-rsvp", limit=45, window_seconds=600)),
    ],
)
async def submit_reply(site_id: uuid.UUID, body: ReplyIn, db: DbSession) -> dict[str, Any]:
    if await db.get(InvitationSite, site_id) is None:
        raise NotFoundError()
    values = body.model_dump(exclude={"guest_id"})
    if body.attendance == "Can't come":
        values["party"] = 0
        values["events"] = []
    statement = insert(InvitationReply).values(site_id=site_id, guest_id=body.guest_id, **values)
    await db.execute(statement.on_conflict_do_update(index_elements=["site_id", "guest_id"], set_=values))
    await db.commit()
    return {"saved": True}
