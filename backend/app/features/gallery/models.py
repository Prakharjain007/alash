import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, Timestamps, UUIDPrimaryKey


class Theme(StrEnum):
    CLASSIC = "classic"
    MARIGOLD = "marigold"
    NIGHT = "night"
    PASTEL = "pastel"
    EDITORIAL = "editorial"
    FILM = "film"
    # Indian wedding palettes
    HALDI = "haldi"
    MEHENDI = "mehendi"
    RANI = "rani"
    PEACOCK = "peacock"
    ROYAL = "royal"


class AccessMode(StrEnum):
    PIN = "pin"  # 4-6 digit PIN
    ALBUM_DATE = "album_date"  # album ID + shoot date


class Visibility(StrEnum):
    PRIVATE = "private"  # people with access see every photo
    FACE_ONLY = "face_only"  # guests see only photos they appear in (selectors still see all)


class SelectionMarks(StrEnum):
    """Which choice buttons the family gets. Simple albums don't need all three."""

    ALL = "all"  # Selected, Important, Remove
    SELECTED_REMOVED = "selected_removed"
    SELECTED_IMPORTANT = "selected_important"
    SELECTED = "selected"


class DownloadSize(StrEnum):
    """Download copies, smallest first. Guests get at most High; the couple may get the original."""

    SOCIAL = "social"  # 1080 px, Instagram's and WhatsApp's own size
    WEB = "web"  # High: the 2048 px display copy
    ORIGINAL = "original"  # from the studio's Drive


DOWNLOAD_ORDER = [DownloadSize.SOCIAL, DownloadSize.WEB, DownloadSize.ORIGINAL]


def sizes_up_to(largest: str) -> list[DownloadSize]:
    """Every size a visitor may download, largest first (unknown values allow High and smaller)."""
    try:
        top = DOWNLOAD_ORDER.index(DownloadSize(largest))
    except ValueError:
        top = 1
    return list(reversed(DOWNLOAD_ORDER[: top + 1]))


def allowed_marks(mode: str) -> list[Mark]:
    """The marks a gallery's selectors may use; unknown modes offer all three."""
    marks: dict[str, list[Mark]] = {
        SelectionMarks.SELECTED_REMOVED.value: [Mark.SELECTED, Mark.REMOVED],
        SelectionMarks.SELECTED_IMPORTANT.value: [Mark.SELECTED, Mark.IMPORTANT],
        SelectionMarks.SELECTED.value: [Mark.SELECTED],
    }
    return marks.get(str(mode), [Mark.SELECTED, Mark.IMPORTANT, Mark.REMOVED])


class Gallery(UUIDPrimaryKey, Timestamps, Base):
    """The client-facing gallery of one booking, with its access and selection settings."""

    __tablename__ = "galleries"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"))
    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), unique=True)
    code: Mapped[str] = mapped_column(String(12), unique=True)  # in the gallery's links
    # Typed with the shoot date in "album ID + date" mode. Never in a link, so having the link
    # alone isn't enough to open the gallery.
    album_id: Mapped[str] = mapped_column(String(12))
    guest_code: Mapped[str] = mapped_column(String(6), unique=True)  # 6-digit code for guests (S5)
    title: Mapped[str] = mapped_column(String(160))
    published: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    theme: Mapped[Theme] = mapped_column(String(12), default=Theme.CLASSIC)
    access_mode: Mapped[AccessMode] = mapped_column(String(12), default=AccessMode.PIN)
    pin_hash: Mapped[str | None] = mapped_column(String(255))
    # Bumped when the PIN or access mode changes: earlier access cookies carry the old number and
    # stop working, so a leaked PIN can be cut off by changing it.
    access_version: Mapped[int] = mapped_column(default=1, server_default=text("1"))
    visibility: Mapped[Visibility] = mapped_column(String(12), default=Visibility.PRIVATE)
    cover_photo_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("photos.id", ondelete="SET NULL"))
    watermark: Mapped[bool] = mapped_column(default=True, server_default=text("true"))
    guest_downloads: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    client_downloads: Mapped[bool] = mapped_column(default=True, server_default=text("true"))
    selection_enabled: Mapped[bool] = mapped_column(default=True, server_default=text("true"))
    selection_marks: Mapped[SelectionMarks] = mapped_column(
        String(20), default=SelectionMarks.ALL, server_default=SelectionMarks.ALL.value
    )
    pick_limit: Mapped[int | None] = mapped_column(Integer)
    selection_deadline: Mapped[datetime | None]
    screenshot_protection: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    daily_reminders: Mapped[bool] = mapped_column(default=True, server_default=text("true"))
    expires_at: Mapped[datetime]  # 1-year validity by default
    # Days-before-closing warning already sent to the studio (7, then 1); reset when the date moves.
    expiry_warned: Mapped[int | None] = mapped_column(Integer)
    instagram_url: Mapped[str | None] = mapped_column(String(300))
    # Order photos by a "best first" score (sharpness plus the family's picks and downloads) and
    # show the top ones as highlights.
    best_first: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    # After delivery only the owner may add or remove photos.
    uploads_locked: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    # Listed on the studio's one QR page while it is published, has face search and hasn't expired.
    on_studio_qr: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    ai_enabled: Mapped[bool] = mapped_column(
        default=False, server_default=text("false")
    )  # uses an AI event credit
    # When the gallery was first published and Spotlight first turned on: yearly plan limits count these.
    first_published_at: Mapped[datetime | None]
    ai_enabled_at: Mapped[datetime | None]
    # Guests and growth (owner decision 2026-11-29). All off by default, shown after the consent screen
    # and never to the couple or family. The Instagram step only links to the studio's Instagram;
    # nobody can verify a follow.
    instagram_step: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    # What guests are asked before searching: {"name"|"mobile"|"email": "off"|"optional"|"required"}
    guest_details: Mapped[dict[str, str]] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb")
    )
    # The largest copy each side may download (DownloadSize): guests social|web, family web|original
    guest_download_size: Mapped[str] = mapped_column(
        String(8), default=DownloadSize.WEB, server_default=DownloadSize.WEB.value
    )
    client_download_size: Mapped[str] = mapped_column(
        String(8), default=DownloadSize.ORIGINAL, server_default=DownloadSize.ORIGINAL.value
    )
    # Drive folder ids created for selection exports, and copies already made (photo id -> file id)
    export_state: Mapped[dict[str, Any]] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb")
    )


class Selector(UUIDPrimaryKey, Timestamps, Base):
    """A person picking photos (the couple, family members). Each has a private link."""

    __tablename__ = "gallery_selectors"

    gallery_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("galleries.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str | None] = mapped_column(String(20))
    is_primary: Mapped[bool] = mapped_column(default=False)  # the couple: sees everyone's picks, submits
    token: Mapped[str] = mapped_column(String(64), unique=True)
    pick_limit: Mapped[int | None] = mapped_column(Integer)  # overrides the gallery limit
    can_see_others: Mapped[bool] = mapped_column(default=False)
    color: Mapped[str] = mapped_column(String(7), default="#1b2340")
    last_seen_at: Mapped[datetime | None]
    submitted_at: Mapped[datetime | None]
    last_reminded_at: Mapped[datetime | None]
    # WhatsApp reminders sent so far; capped (each one is a paid template message).
    reminders_sent: Mapped[int] = mapped_column(SmallInteger, default=0, server_default=text("0"))


class Mark(StrEnum):
    SELECTED = "selected"
    IMPORTANT = "important"
    REMOVED = "removed"


class Pick(UUIDPrimaryKey, Base):
    __tablename__ = "gallery_picks"

    selector_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("gallery_selectors.id", ondelete="CASCADE"))
    photo_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("photos.id", ondelete="CASCADE"), index=True)
    mark: Mapped[Mark | None] = mapped_column(String(10))
    comment: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())

    __table_args__ = (UniqueConstraint("selector_id", "photo_id"),)


class Favourite(Base):
    """A family member's private heart on a photo: only they see it, the studio never does.
    Separate from the album picks; "Use my favourites" turns them into Selected picks."""

    __tablename__ = "gallery_favourites"

    selector_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("gallery_selectors.id", ondelete="CASCADE"), primary_key=True
    )
    photo_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("photos.id", ondelete="CASCADE"), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class GalleryView(UUIDPrimaryKey, Base):
    """Who opened the gallery (analytics: views and downloads, PRD M)."""

    __tablename__ = "gallery_views"

    gallery_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("galleries.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(12))  # view | download
    actor: Mapped[str] = mapped_column(String(20))  # selector | viewer | guest
    actor_id: Mapped[uuid.UUID | None]
    actor_name: Mapped[str | None] = mapped_column(String(120))
    photo_id: Mapped[uuid.UUID | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    count: Mapped[int] = mapped_column(SmallInteger, default=1)

    __table_args__ = (Index("ix_gallery_views_gallery_created", "gallery_id", "created_at"),)


class GalleryDriveLink(UUIDPrimaryKey, Base):
    """Read-only Google Drive access the couple was given to originals in the studio's own Drive.

    Originals never pass through our servers: `all` shares each function's Drive folder, `picks`
    and `favourites` copy those originals into a dated folder inside the studio's Drive and share it
    (the copies go to the Drive bin after a few days), and `file` shares one original. Every link is
    closed when `expires_at` passes or the gallery expires (null `expires_at` = with the gallery).
    `links` holds one entry per Drive item: {label, url, drive_id, connection_id, copied}."""

    __tablename__ = "gallery_drive_links"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"))
    gallery_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("galleries.id", ondelete="CASCADE"))
    selector_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("gallery_selectors.id", ondelete="CASCADE")
    )
    scope: Mapped[str] = mapped_column(String(12))  # all | picks | favourites | file
    photo_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("photos.id", ondelete="CASCADE"))
    digest: Mapped[str] = mapped_column(String(64))  # which photos (copies are remade when picks change)
    status: Mapped[str] = mapped_column(String(12), default="preparing")  # preparing|ready|failed|closed
    links: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list, server_default=text("'[]'"))
    photo_count: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    skipped: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    error: Mapped[str | None] = mapped_column(String(300))
    expires_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    closed_at: Mapped[datetime | None]

    __table_args__ = (Index("ix_gallery_drive_links_gallery_scope", "gallery_id", "scope"),)
