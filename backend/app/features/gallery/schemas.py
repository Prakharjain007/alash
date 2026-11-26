import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, HttpUrl, StringConstraints

from app.core.region import Country
from app.features.auth.schemas import Phone
from app.features.gallery.models import AccessMode, Mark, Theme, Visibility
from app.features.studios.links import SocialLink

# New PINs are 6 digits (a million combinations); PINs set earlier (4-6 digits) still open their gallery.
NewPin = Annotated[str, StringConstraints(pattern=r"^\d{6}$")]
Pin = Annotated[str, StringConstraints(pattern=r"^\d{4,6}$")]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


class GallerySettingsIn(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=160)] | None = (
        None
    )
    published: bool | None = None
    theme: Theme | None = None
    access_mode: AccessMode | None = None
    pin: NewPin | None = Field(
        default=None, description="Sets a new 6-digit PIN; omit to keep the current one"
    )
    visibility: Visibility | None = None
    cover_photo_id: uuid.UUID | None = None
    watermark: bool | None = None
    guest_downloads: bool | None = None
    client_downloads: bool | None = None
    selection_enabled: bool | None = None
    pick_limit: Annotated[int, Field(ge=1, le=10_000)] | None = None
    clear_pick_limit: bool = False
    selection_deadline: datetime | None = None
    clear_deadline: bool = False
    screenshot_protection: bool | None = None
    daily_reminders: bool | None = None
    expires_at: datetime | None = None
    instagram_url: HttpUrl | None = None
    ai_enabled: bool | None = Field(default=None, description="Turning on uses one AI event credit")
    best_first: bool | None = Field(
        default=None,
        description="Sharpest photos first in each folder, with a highlights strip of the most-loved",
    )
    uploads_locked: bool | None = Field(
        default=None,
        description=(
            "Delivered: photographers and editors can no longer upload; owners and managers still can"
        ),
    )
    on_studio_qr: bool | None = Field(default=None, description="List this event on the studio's QR page")


class SelectorIn(BaseModel):
    name: Name
    phone: Phone | None = None
    pick_limit: Annotated[int, Field(ge=1, le=10_000)] | None = None
    can_see_others: bool = False
    color: Annotated[str, StringConstraints(pattern=r"^#[0-9a-fA-F]{6}$")] = "#8a5d00"


class SelectorOut(BaseModel):
    id: uuid.UUID
    name: str
    phone: str | None
    is_primary: bool
    pick_limit: int | None
    can_see_others: bool
    color: str
    link: str
    last_seen_at: datetime | None
    submitted_at: datetime | None
    selected: int
    important: int
    removed: int


class GalleryOut(BaseModel):
    id: uuid.UUID
    order_id: uuid.UUID
    code: str
    album_id: str
    guest_code: str
    title: str
    published: bool
    theme: Theme
    access_mode: AccessMode
    pin_set: bool
    visibility: Visibility
    cover_photo_id: uuid.UUID | None
    watermark: bool
    guest_downloads: bool
    client_downloads: bool
    selection_enabled: bool
    pick_limit: int | None
    selection_deadline: datetime | None
    screenshot_protection: bool
    daily_reminders: bool
    expires_at: datetime
    instagram_url: str | None
    ai_enabled: bool
    best_first: bool
    uploads_locked: bool
    on_studio_qr: bool
    view_link: str
    guest_link: str
    photo_count: int
    selectors: list[SelectorOut]
    views: int
    downloads: int
    # The selection's Selected folder in each Google account it was exported to (download from there).
    drive_export_urls: list[str]


class PickSummary(BaseModel):
    selector_id: uuid.UUID
    selector_name: str
    color: str
    mark: Mark | None
    comment: str | None


class PhotoPicks(BaseModel):
    photo_id: uuid.UUID
    folder_id: uuid.UUID
    filename: str
    thumb_url: str | None
    picks: list[PickSummary]


class ExportOut(BaseModel):
    queued: int
    skipped_not_in_drive: int


# --- public gallery ------------------------------------------------------------------------


class AccessIn(BaseModel):
    pin: Pin | None = None
    album_code: (
        Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, max_length=12)] | None
    ) = None
    shoot_date: date | None = None
    selector_token: Annotated[str, StringConstraints(max_length=64)] | None = None


class PublicFolder(BaseModel):
    id: uuid.UUID
    name: str
    photo_count: int


class StalledSelection(BaseModel):
    """A selector who hasn't picked anything for a while, while their selection is still open."""

    order_id: uuid.UUID
    gallery_title: str
    selector_name: str
    picked: int
    last_activity_at: datetime


class FamilyIn(BaseModel):
    """A family member the couple adds as a selector from their own link."""

    name: Name
    phone: Phone | None = None


class FamilyMember(BaseModel):
    id: uuid.UUID
    name: str
    link: str
    picked: int
    submitted: bool


class Me(BaseModel):
    kind: Literal["selector", "viewer", "guest"]
    name: str | None
    is_primary: bool
    pick_limit: int | None
    picked: int
    can_see_others: bool
    submitted: bool
    color: str | None


class Highlight(BaseModel):
    """One of the top photos shown first in a "best first" gallery."""

    id: uuid.UUID
    folder_id: uuid.UUID
    thumb_url: str | None
    screen_url: str | None


class PublicGallery(BaseModel):
    code: str
    title: str
    studio_name: str
    studio_country: Country = Field(default="IN", description="Sets the phone code and currency shown")
    studio_logo_url: str | None
    brand_color: str | None
    theme: Theme
    access_mode: AccessMode
    has_access: bool
    cover_url: str | None
    expired: bool
    face_only: bool
    selection_open: bool
    selection_deadline: datetime | None
    screenshot_protection: bool
    can_download: bool
    instagram_url: str | None
    studio_phone: str | None
    studio_links: list[SocialLink] = []
    me: Me | None
    folders: list[PublicFolder]
    highlights: list[Highlight] = Field(
        default=[], description="Top photos first; empty unless the studio turned on best first"
    )


class OtherMark(BaseModel):
    name: str
    color: str
    mark: Mark


class PublicPhoto(BaseModel):
    id: uuid.UUID
    folder_id: uuid.UUID
    filename: str
    width: int | None
    height: int | None
    taken_at: datetime | None
    thumb_url: str | None
    display_url: str | None
    screen_url: str | None  # the display copy scaled to 1280 px, for phones' full view
    my_mark: Mark | None
    my_comment: str | None
    others: list[OtherMark]


class PublicPhotoPage(BaseModel):
    items: list[PublicPhoto]
    total: int


class PickIn(BaseModel):
    mark: Mark | None = None
    comment: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] | None = None


class PickOut(BaseModel):
    photo_id: uuid.UUID
    mark: Mark | None
    comment: str | None
    picked: int
    pick_limit: int | None


class DownloadOut(BaseModel):
    url: str


class ZipOut(BaseModel):
    """A folder ZIP: `ready` with a short-lived `url`, or still being prepared (ask again)."""

    ready: bool
    url: str | None = None
    photo_count: int
