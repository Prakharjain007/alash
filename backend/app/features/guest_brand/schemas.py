"""The guest page look: what a studio may set, the templates, and what the guest page receives."""

from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

from app.features.billing.schemas import HexColour, WebFont

Mode = Literal["light", "dark"]
Tone = Literal["neutral", "warm", "tinted", "custom"]
Corners = Literal["square", "soft", "round"]
Grid = Literal["square", "masonry", "editorial"]
Buttons = Literal["filled", "outline", "pill"]
Hero = Literal["cover", "framed", "minimal"]
Fit = Literal["cover", "contain"]
# Bundled OFL fonts (the same files the quotation PDFs embed); see design.FONTS.
HeadingFont = Literal[
    "cormorant", "playfair", "cinzel", "marcellus", "dm_serif", "great_vibes", "jost", "manrope", "inter"
]
BodyFont = Literal["inter", "manrope", "jost"]
TemplateId = Literal[
    "classic_ivory", "midnight_gold", "floral_blush", "minimal_mono", "royal_heritage", "mehendi_garden"
]

ShortLine = Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)]
Title = Annotated[str, StringConstraints(strip_whitespace=True, max_length=160)]
Welcome = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]
Percent = Annotated[int, Field(ge=0, le=100)]

MIN_OVERLAY = 20
MAX_OVERLAY = 85


class GuestLook(BaseModel):
    """Everything about how the guest pages look. A template sets all of it; any part can be tweaked."""

    template: TemplateId = "classic_ivory"
    mode: Mode = "light"
    tone: Tone = Field(
        default="warm", description="The page colour: neutral, warm, tinted by the accent, or custom"
    )
    background: HexColour | None = Field(default=None, description="The page colour when tone is custom")
    accent: HexColour = "#7a5a2f"
    heading_font: HeadingFont = "cormorant"
    body_font: BodyFont = "inter"
    corners: Corners = "soft"
    grid: Grid = "editorial"
    buttons: Buttons = "filled"
    hero: Hero = Field(default="cover", description="cover: photo behind the title; framed; minimal band")
    cover_fit: Fit = "cover"
    focal_x: Percent = Field(default=50, description="The part of the cover photo kept in view, % from left")
    focal_y: Percent = Field(default=50, description="% from top")
    overlay: Annotated[int, Field(ge=MIN_OVERLAY, le=MAX_OVERLAY)] = Field(
        default=45, description="How much the cover photo is darkened behind text (%)"
    )
    display_name: ShortLine | None = Field(default=None, description="Shown instead of the studio's name")
    event_title: Title | None = Field(default=None, description="Shown instead of the gallery's title")
    welcome: Welcome | None = Field(default=None, description="A short line under the title")


class GuestPalette(BaseModel):
    """The colours worked out from the look, every text pair checked at 4.5:1."""

    bg: str
    surface: str
    ink: str
    soft: str
    accent: str
    accent_text: str
    on_accent: str
    tint: str
    line: str
    scrim: str  # the colour laid over the cover photo behind text


class GuestTemplate(BaseModel):
    id: TemplateId
    name: str
    description: str
    look: GuestLook
    palette: GuestPalette


class FontOption(BaseModel):
    id: str
    label: str
    kind: str  # serif | sans | script
    heading: bool
    body: bool
    faces: list[WebFont]


class GuestBrandOptions(BaseModel):
    templates: list[GuestTemplate]
    fonts: list[FontOption]


class GuestBrandIn(BaseModel):
    """A look plus its images. For each image send the key it has now (kept), the key of a new upload
    (checked and re-encoded), or null (removed)."""

    look: GuestLook
    cover_key: Annotated[str, StringConstraints(max_length=300)] | None = None
    logo_key: Annotated[str, StringConstraints(max_length=300)] | None = None


class GuestBrandOut(BaseModel):
    scope: Literal["studio", "event"]
    saved: bool = Field(description="studio: a look is saved; event: this event has its own look")
    look: GuestLook
    palette: GuestPalette
    contrast_notes: list[str] = Field(description="What was adjusted so text stays readable")
    cover_key: str | None
    logo_key: str | None
    cover_url: str | None
    logo_url: str | None = Field(description="The guest-page logo, else the studio logo")
    studio_name: str
    event_title: str | None = None
    white_label: bool = Field(description="The studio hides Studio Slate on client pages")
    white_label_allowed: bool = Field(description="The studio's plan allows white label")


ImageKind = Literal["cover", "logo"]
ImageType = Literal["image/png", "image/jpeg", "image/webp"]


class BrandUploadIn(BaseModel):
    kind: ImageKind
    content_type: ImageType
    size_bytes: Annotated[int, Field(gt=0, le=10 * 1024 * 1024)]


class BrandUploadOut(BaseModel):
    key: str
    upload_url: str
    method: str
    headers: dict[str, str]
    expires_in: int


class GuestPageLook(BaseModel):
    """What the guest page needs to draw itself, and nothing more."""

    template: TemplateId
    mode: Mode
    corners: Corners
    grid: Grid
    buttons: Buttons
    hero: Hero
    cover_fit: Fit
    focal_x: int
    focal_y: int
    overlay: int
    display_name: str | None
    event_title: str | None
    welcome: str | None
    cover_url: str | None
    cover_small_url: str | None
    logo_url: str | None
    palette: GuestPalette
    heading_font: str
    body_font: str
    fonts: list[WebFont] = Field(
        description="Font files to load; the app's own Inter and Cormorant aren't listed"
    )
