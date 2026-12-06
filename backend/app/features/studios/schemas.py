import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, EmailStr, Field, HttpUrl, StringConstraints

from app.core.permissions import Role
from app.core.region import Country, Currency, valid_timezone
from app.features.auth.schemas import Phone

StudioName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
HexColor = Annotated[str, StringConstraints(pattern=r"^#[0-9a-fA-F]{6}$")]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)]


def _timezone(value: str) -> str:
    if not valid_timezone(value):
        raise ValueError("Choose a time zone from the list")
    return value


TimeZone = Annotated[str, AfterValidator(_timezone)]


class StudioCreate(BaseModel):
    name: StudioName
    country: Country = Field(default="IN", description="Sets currency, phone code, tax style and time zone")


class OtherLink(BaseModel):
    label: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
    url: HttpUrl


class OtherLinkOut(BaseModel):
    label: str
    url: str


TemplateKey = Literal[
    "booking_family", "booking_crew", "payment_reminder", "gallery_selection", "gallery_view", "guest_link"
]
TemplateText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1500)]


ReminderDetail = Literal["no_date", "no_venue", "no_crew", "no_contact"]
ALL_REMINDER_DETAILS: list[ReminderDetail] = ["no_date", "no_venue", "no_crew", "no_contact"]


class BookingReminderSettings(BaseModel):
    weekly: bool = False
    daily_before_event: bool = False
    details: list[ReminderDetail] = Field(default_factory=lambda: list(ALL_REMINDER_DETAILS), max_length=4)


class StudioUpdate(BaseModel):
    booking_reminders: BookingReminderSettings | None = None
    name: StudioName | None = None
    brand_color: HexColor | None = None
    phone: Phone | None = None
    email: EmailStr | None = None
    address: ShortText | None = None
    city: Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)] | None = None
    website: HttpUrl | None = None
    instagram: HttpUrl | None = None
    google_review_url: HttpUrl | None = Field(
        default=None, description="Your Google review link (g.page/r/…); galleries show a review card"
    )
    facebook: HttpUrl | None = None
    youtube: HttpUrl | None = None
    whatsapp: Phone | None = None
    lead_whatsapp_alerts: bool | None = Field(
        default=None, description="Send new enquiries to the studio's WhatsApp number too"
    )
    white_label: bool | None = Field(
        default=None, description="Hide Studio Slate on client pages and send emails in the studio's name"
    )
    solo_mode: bool | None = Field(
        default=None, description="Hide team and crew tools while the studio is one person"
    )
    other_links: Annotated[list[OtherLink], Field(max_length=5)] | None = None
    country: Country | None = Field(
        default=None, description="Can change only until the studio has recorded any money"
    )
    timezone: TimeZone | None = None
    message_templates: dict[TemplateKey, TemplateText] | None = Field(
        default=None, description="Your wording for drafted WhatsApp messages; {} goes back to ours"
    )


class StudioOut(BaseModel):
    id: uuid.UUID
    name: str
    logo_url: str | None
    brand_color: str | None
    phone: str | None
    email: str | None
    address: str | None
    city: str | None
    website: str | None
    instagram: str | None
    google_review_url: str | None
    facebook: str | None
    youtube: str | None
    whatsapp: str | None
    lead_whatsapp_alerts: bool
    solo_mode: bool
    white_label: bool = False
    other_links: list[OtherLinkOut]
    country: Country
    currency: Currency
    timezone: str
    onboarding_completed: bool
    created_at: datetime
    booking_reminders: BookingReminderSettings = Field(default_factory=BookingReminderSettings)
    message_templates: dict[str, str] = Field(default_factory=dict)


class MyStudioOut(BaseModel):
    id: uuid.UUID
    name: str
    role: Role


LogoContentType = Literal["image/png", "image/jpeg", "image/webp"]


class LogoUploadRequest(BaseModel):
    content_type: LogoContentType
    size_bytes: Annotated[int, Field(gt=0, le=2_097_152)]


class LogoUploadOut(BaseModel):
    key: str
    upload_url: str
    method: str
    headers: dict[str, str]
    expires_in: int


class LogoConfirm(BaseModel):
    key: Annotated[str, StringConstraints(max_length=300)]
