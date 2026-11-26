"""Request and response models for the guest app and the studio people view."""

import uuid
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from app.core.region import Country
from app.features.auth.schemas import Phone
from app.features.studios.links import SocialLink


class GuestEvent(BaseModel):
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
    studio_phone: str | None
    studio_links: list[SocialLink] = []
    theme: str = Field(default="classic", description="The event gallery's colour theme")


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
