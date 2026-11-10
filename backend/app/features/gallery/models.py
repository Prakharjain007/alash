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


class AccessMode(StrEnum):
    PIN = "pin"  # 4-6 digit PIN
    ALBUM_DATE = "album_date"  # album ID + shoot date


class Visibility(StrEnum):
    PRIVATE = "private"  # people with access see every photo
    FACE_ONLY = "face_only"  # guests see only photos they appear in (selectors still see all)


class Gallery(UUIDPrimaryKey, Timestamps, Base):
    """The client-facing gallery of one booking, with its access and selection settings."""

    __tablename__ = "galleries"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"))
    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), unique=True)
    code: Mapped[str] = mapped_column(String(12), unique=True)  # album ID shown to clients, used in links
    guest_code: Mapped[str] = mapped_column(String(6), unique=True)  # 6-digit code for guests (S5)
    title: Mapped[str] = mapped_column(String(160))
    published: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    theme: Mapped[Theme] = mapped_column(String(12), default=Theme.CLASSIC)
    access_mode: Mapped[AccessMode] = mapped_column(String(12), default=AccessMode.PIN)
    pin_hash: Mapped[str | None] = mapped_column(String(255))
    visibility: Mapped[Visibility] = mapped_column(String(12), default=Visibility.PRIVATE)
    cover_photo_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("photos.id", ondelete="SET NULL"))
    watermark: Mapped[bool] = mapped_column(default=True, server_default=text("true"))
    guest_downloads: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    client_downloads: Mapped[bool] = mapped_column(default=True, server_default=text("true"))
    selection_enabled: Mapped[bool] = mapped_column(default=True, server_default=text("true"))
    pick_limit: Mapped[int | None] = mapped_column(Integer)
    selection_deadline: Mapped[datetime | None]
    screenshot_protection: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    daily_reminders: Mapped[bool] = mapped_column(default=True, server_default=text("true"))
    expires_at: Mapped[datetime]  # 1-year validity by default
    instagram_url: Mapped[str | None] = mapped_column(String(300))
    ai_enabled: Mapped[bool] = mapped_column(
        default=False, server_default=text("false")
    )  # uses an AI event credit
    featured: Mapped[bool] = mapped_column(
        default=False, server_default=text("false")
    )  # shown on the portfolio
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
