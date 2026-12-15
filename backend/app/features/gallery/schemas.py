import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, HttpUrl, StringConstraints

from app.core.region import Country
from app.features.auth.schemas import Phone
from app.features.gallery.models import AccessMode, Mark, SelectionMarks, Theme, Visibility
from app.features.studios.links import SocialLink

# New PINs are 6 digits (a million combinations); PINs set earlier (4-6 digits) still open their gallery.
NewPin = Annotated[str, StringConstraints(pattern=r"^\d{6}$")]
Pin = Annotated[str, StringConstraints(pattern=r"^\d{4,6}$")]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


WatermarkPosition = Literal[
    "top_left",
    "top_center",
    "top_right",
    "center_left",
    "center",
    "center_right",
    "bottom_left",
    "bottom_center",
    "bottom_right",
]


class WatermarkStyle(BaseModel):
    """How the watermark looks. Applied on the fly to photos shown to viewers and guests."""

    mode: Literal["text", "logo"] = "text"
    text: Annotated[str, StringConstraints(strip_whitespace=True, max_length=40)] | None = Field(
        default=None, description="Empty: the studio name"
    )
    position: WatermarkPosition = "bottom_right"
    size: Annotated[int, Field(ge=5, le=60)] = Field(default=22, description="Width, % of the photo's width")
    opacity: Annotated[int, Field(ge=10, le=100)] = 60
    margin: Annotated[int, Field(ge=0, le=15)] = Field(
        default=3, description="Space from the edge, % of the photo's shorter side"
    )


class WatermarkOut(BaseModel):
    style: WatermarkStyle
    studio_name: str
    logo_url: str | None = Field(description="The studio logo, for the preview; none until one is uploaded")


Ask = Literal["off", "optional", "required"]
GuestDownloadSize = Literal["social", "web"]
ClientDownloadSize = Literal["web", "original"]
DownloadSizeName = Literal["social", "web", "original"]


class GuestDetailsAsk(BaseModel):
    """What guests are asked after the consent screen, before they search. All off by default, so
    guests search without signing in (decision 2026-11-26) unless the studio turns this on."""

    name: Ask = "off"
    mobile: Ask = Field(default="off", description="A required mobile is checked with a WhatsApp code")
    email: Ask = "off"

    def asks_anything(self) -> bool:
        return any(v != "off" for v in (self.name, self.mobile, self.email))


class InstagramStep(BaseModel):
    """A "Follow us" card for guests and view-only visitors: Instagram and/or Facebook links. It never
    blocks anything (it can be dismissed) and a follow can't be verified."""

    url: str | None = Field(default=None, description="The studio's Instagram link")
    handle: str | None = Field(default=None, description="e.g. @aanganstudio")
    facebook_url: str | None = None


class GalleryDefaults(BaseModel):
    """Settings copied into every new gallery the studio makes. Galleries made earlier keep their own."""

    theme: Theme = Theme.CLASSIC
    access_mode: AccessMode = AccessMode.PIN
    visibility: Visibility = Visibility.PRIVATE
    watermark: bool = True
    client_downloads: bool = True
    guest_downloads: bool = False
    screenshot_protection: bool = False
    best_first: bool = False
    selection_enabled: bool = True
    selection_marks: SelectionMarks = SelectionMarks.ALL
    daily_reminders: bool = True
    pick_limit: Annotated[int, Field(ge=1, le=10_000)] | None = None
    selection_days: Annotated[int, Field(ge=1, le=365)] | None = Field(
        default=None,
        description="Selection closes this many days after the gallery is made (none: no deadline)",
    )
    validity_days: Annotated[int, Field(ge=7, le=365)] = Field(
        default=365, description="Links work this long; the plan may shorten it when the gallery is shared"
    )
    renewal_price_paise: Annotated[int, Field(ge=100, le=10_000_000)] | None = Field(
        default=None, description="What the family pays to keep a gallery open longer; none: no offer"
    )
    renewal_days: Annotated[int, Field(ge=30, le=730)] = Field(
        default=365, description="How much longer a paid renewal keeps the gallery open"
    )
    instagram_step: bool = Field(
        default=False,
        description="Guests see 'Follow us on Instagram' after consent (needs the studio's link)",
    )
    guest_details: GuestDetailsAsk = Field(default_factory=GuestDetailsAsk)
    guest_download_size: GuestDownloadSize = Field(
        default="web", description="Largest copy guests may download: social 1080 px or high 2048 px"
    )
    client_download_size: ClientDownloadSize = Field(
        default="original", description="Largest copy the couple and family may download"
    )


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
    selection_marks: SelectionMarks | None = None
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
    instagram_step: bool | None = None
    guest_details: GuestDetailsAsk | None = None
    guest_download_size: GuestDownloadSize | None = None
    client_download_size: ClientDownloadSize | None = None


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


class GuestSearchStats(BaseModel):
    photos_indexed: int
    guests_searched: int
    guests_matched: int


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
    selection_marks: SelectionMarks
    pick_limit: int | None
    selection_deadline: datetime | None
    screenshot_protection: bool
    daily_reminders: bool
    expires_at: datetime
    instagram_url: str | None
    ai_enabled: bool
    guest_search: GuestSearchStats | None = None
    best_first: bool
    uploads_locked: bool
    on_studio_qr: bool
    instagram_step: bool
    studio_instagram: str | None = Field(
        description="The studio Instagram (or else Facebook) link the follow card uses; null: none set"
    )
    guest_details: GuestDetailsAsk
    guest_download_size: GuestDownloadSize
    client_download_size: ClientDownloadSize
    view_link: str
    guest_link: str
    photo_count: int
    selectors: list[SelectorOut]
    views: int
    downloads: int
    # The selection's Selected folder in each Google account it was exported to (download from there).
    drive_export_urls: list[str]
    # When the Selected copies in Drive go to the Drive bin (null = nothing exported or already deleted)
    drive_export_delete_on: datetime | None = None
    drive_export_gb: float | None = None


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


class ExportCleanupOut(BaseModel):
    """The Selected copies are going to the Drive bin (Google empties it after 30 days)."""

    queued: bool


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
    white_label: bool = Field(default=False, description="The studio hides Studio Slate on client pages")
    review_url: str | None = Field(default=None, description="The studio's Google review link, if set")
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
    marks: list[Mark] = Field(
        default=[Mark.SELECTED, Mark.IMPORTANT, Mark.REMOVED], description="The choice buttons offered"
    )
    selection_deadline: datetime | None
    screenshot_protection: bool
    can_download: bool
    download_sizes: list[DownloadSizeName] = Field(
        default=[], description="Sizes this visitor may download, largest first (empty: none)"
    )
    instagram_step: InstagramStep | None = Field(
        default=None, description="Only for viewers who aren't the couple or family"
    )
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


class FavouritesPicked(BaseModel):
    picked: int
    skipped: int = Field(description="Favourites left out because the pick limit was reached")


class PersonNameIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)] | None = None


class FavouriteIn(BaseModel):
    on: bool


class PickOut(BaseModel):
    photo_id: uuid.UUID
    mark: Mark | None
    comment: str | None
    picked: int
    pick_limit: int | None


class DownloadOut(BaseModel):
    url: str


class ZipOut(BaseModel):
    """A ZIP of web-size copies: `ready` with a short-lived `url`, or still being prepared (ask
    again). Big sets come in `parts` of up to 300 photos; ask for each `part` (0-based)."""

    ready: bool
    url: str | None = None
    photo_count: int
    part: int = 0
    parts: int = 1


class DriveLinkItem(BaseModel):
    label: str
    url: str


class DriveLinkOut(BaseModel):
    """Originals in the studio's Google Drive, read-only: ask until `status` is not "preparing".
    `skipped` photos haven't reached Drive yet. Links stop working at `expires_at` (or when the
    gallery closes, when it is null)."""

    status: Literal["preparing", "ready", "failed"]
    links: list[DriveLinkItem] = []
    photo_count: int = 0
    skipped: int = 0
    expires_at: datetime | None = None
    error: str | None = None
