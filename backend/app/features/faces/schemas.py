"""Request and response models for the guest app and the studio people view."""

import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

from app.core.region import Country
from app.features.auth.schemas import Email, Phone
from app.features.gallery.schemas import GuestDetailsAsk, InstagramStep
from app.features.guest_brand.schemas import GuestPageLook
from app.features.studios.links import SocialLink


class GuestEvent(BaseModel):
    indexing_pending: bool = False
    ready_email_requested: bool = False
    white_label: bool = Field(default=False, description="The studio hides Studio Slate on client pages")
    title: str
    studio_name: str
    studio_country: Country = Field(default="IN", description="Sets the phone code and currency shown")
    studio_logo_url: str | None
    brand_color: str | None
    google_enabled: bool
    whatsapp_enabled: bool = Field(description="False until WhatsApp is set up: guests sign in with Google")
    signed_in: bool
    name: str | None
    consented: bool
    matched: bool
    downloads: bool
    instagram_url: str | None
    review_url: str | None = Field(default=None, description="The studio's Google review link, if set")
    slate_review_url: str | None = Field(
        default=None, description="Studio Slate's own review link; none when the studio is white-label"
    )
    starts_on: date | None = Field(default=None, description="The first dated function of the wedding")
    ends_on: date | None = Field(default=None, description="The last dated function, when it differs")
    venue: str | None = Field(default=None, description="Where most of the functions were held")
    studio_phone: str | None
    studio_links: list[SocialLink] = []
    theme: str = Field(default="classic", description="The event gallery's colour theme")
    look: GuestPageLook | None = Field(
        default=None, description="The studio's guest page look; none: the event theme is used"
    )
    instagram_step: InstagramStep | None = Field(
        default=None, description="Shown once after consent, before the search; a follow isn't checked"
    )
    details: GuestDetailsAsk | None = Field(
        default=None, description="What to ask after consent, before the search; none when nothing is asked"
    )
    details_done: bool = Field(default=False, description="This guest answered the details form")
    phone_verified: bool = Field(
        default=False, description="This guest's mobile was checked by WhatsApp code"
    )
    download_size: Literal["social", "web"] = Field(
        default="web", description="The size guests' downloads come in"
    )


class GuestDetailsIn(BaseModel):
    """The details form. Fields the gallery doesn't ask for are ignored, never stored."""

    name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] | None = None
    mobile: Phone | None = Field(
        default=None, description="Unverified; a required mobile is checked by WhatsApp code instead"
    )
    email: Email | None = None
    may_contact: bool = Field(default=False, description="The guest's own 'the studio may contact me' tick")


class GuestContact(BaseModel):
    """A guest's details as the studio sees them (only guests who gave any)."""

    id: uuid.UUID
    name: str | None
    mobile: str | None
    mobile_verified: bool
    email: str | None
    may_contact: bool
    joined_at: datetime


class OtpIn(BaseModel):
    phone: Phone


class VerifyIn(BaseModel):
    phone: Phone
    code: Annotated[str, StringConstraints(pattern=r"^\d{6}$")]
    name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] | None = None


class ConsentIn(BaseModel):
    accept: bool


class MatchOut(BaseModel):
    found: int


class FindMoreOut(BaseModel):
    added: int  # new photos found; they appear under "Maybe you"


class ConfirmIn(BaseModel):
    confirmed: list[uuid.UUID] = []
    rejected: list[uuid.UUID] = []


class GuestPhoto(BaseModel):
    id: uuid.UUID
    thumb_url: str | None
    display_url: str | None
    screen_url: str | None  # the display copy scaled to 1280 px, for phones' full view
    download_url: str | None
    confirmed: bool
    width: int | None = Field(default=None, description="So grids keep their shape while loading")
    height: int | None = None


class GuestPhotos(BaseModel):
    yours: list[GuestPhoto]
    maybe: list[GuestPhoto]


class PersonOut(BaseModel):
    id: uuid.UUID
    name: str | None
    is_vip: bool = False
    photo_count: int
    cover_url: str | None
    cover_box: list[float] | None


class PersonIn(BaseModel):
    """Only the fields sent are changed."""

    name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] | None = None
    is_vip: bool | None = Field(default=None, description="VIPs (the couple, parents) are listed first")
