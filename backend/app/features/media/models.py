import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Float,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, Timestamps, UUIDPrimaryKey


class DriveStatus(StrEnum):
    ACTIVE = "active"
    ERROR = "error"  # token revoked or expired: the studio must reconnect


class DriveConnection(UUIDPrimaryKey, Timestamps, Base):
    """The studio's Google Drive, used with the drive.file scope (app-created files only)."""

    __tablename__ = "drive_connections"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"), index=True)
    # A studio can connect several Google accounts (when one fills up). The default one is "active":
    # new originals go there. When it is full, the others take over in `position` order.
    is_default: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    position: Mapped[int] = mapped_column(SmallInteger, default=0, server_default=text("0"))
    google_email: Mapped[str | None] = mapped_column(String(254))
    refresh_token_encrypted: Mapped[str] = mapped_column(Text)
    root_folder_id: Mapped[str | None] = mapped_column(String(128))
    status: Mapped[DriveStatus] = mapped_column(String(10), default=DriveStatus.ACTIVE)
    last_error: Mapped[str | None] = mapped_column(String(300))
    # Google's own storage figures for the account (bytes), refreshed now and then. No limit: unlimited.
    quota_limit: Mapped[int | None] = mapped_column(BigInteger)
    quota_used: Mapped[int | None] = mapped_column(BigInteger)
    quota_checked_at: Mapped[datetime | None]
    # Set when Drive said "storage full"; cleared once it accepts files again or shows free space.
    full_since: Mapped[datetime | None]
    connected_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


# The order a studio's Drives are used in: the active (default) one, then the studio's own order.
DRIVE_ORDER = (DriveConnection.is_default.desc(), DriveConnection.position, DriveConnection.created_at)


class Folder(UUIDPrimaryKey, Timestamps, Base):
    """A photo folder inside a booking (each function gets one automatically; studios add more),
    or the one folder of a share (`share_id`, no booking: kept out of the album and selection)."""

    __tablename__ = "photo_folders"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"))
    order_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"), index=True
    )
    share_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("shares.id", ondelete="CASCADE"), index=True
    )
    function_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("event_functions.id", ondelete="SET NULL")
    )
    name: Mapped[str] = mapped_column(String(120))
    position: Mapped[int] = mapped_column(SmallInteger, default=0)
    hidden: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    # This function folder's originals go to this Drive (overrides the booking's choice).
    drive_connection_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("drive_connections.id", ondelete="SET NULL")
    )
    cover_photo_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("photos.id", ondelete="SET NULL", use_alter=True)
    )

    __table_args__ = (CheckConstraint("(order_id IS NULL) <> (share_id IS NULL)", name="order_or_share"),)


class PhotoStatus(StrEnum):
    UPLOADING = "uploading"  # signed URL issued, waiting for the browser
    PROCESSING = "processing"  # web copies being made
    READY = "ready"  # web copies exist (or RAW: original stored)
    FAILED = "failed"


class DriveSync(StrEnum):
    PENDING = "pending"
    WAITING = "waiting"  # paused (daily quota, connection problem); retried automatically
    DONE = "done"
    FAILED = "failed"
    NOT_CONNECTED = "not_connected"
    SKIPPED = "skipped"  # share photos: the original stays on the studio's own disk


class Photo(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "photos"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"))
    # Exactly one of order_id (a booking's photo) and share_id (a share's photo) is set.
    order_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"))
    share_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("shares.id", ondelete="CASCADE"))
    folder_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("photo_folders.id", ondelete="CASCADE"))
    original_filename: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(80))
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    is_raw: Mapped[bool] = mapped_column(default=False)
    status: Mapped[PhotoStatus] = mapped_column(String(12), default=PhotoStatus.UPLOADING)
    error: Mapped[str | None] = mapped_column(String(300))
    staging_key: Mapped[str | None] = mapped_column(String(300))
    thumb_key: Mapped[str | None] = mapped_column(String(300))
    display_key: Mapped[str | None] = mapped_column(String(300))
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    taken_at: Mapped[datetime | None]
    # 0..1, from the display copy's fine detail; None for photos processed before it existed.
    sharpness: Mapped[float | None] = mapped_column(Float)
    position: Mapped[int] = mapped_column(Integer, default=0)
    drive_status: Mapped[DriveSync] = mapped_column(String(14), default=DriveSync.PENDING)
    drive_file_id: Mapped[str | None] = mapped_column(String(128))
    # Which Google account holds the original (a booking can span several).
    drive_connection_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("drive_connections.id", ondelete="SET NULL")
    )
    drive_attempts: Mapped[int] = mapped_column(SmallInteger, default=0, server_default=text("0"))
    faces_status: Mapped[str] = mapped_column(String(10), default="pending", server_default="pending")
    uploaded_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    __table_args__ = (
        Index("ix_photos_folder_position", "folder_id", "position"),
        Index("ix_photos_order", "order_id"),
        Index("ix_photos_studio_drive", "studio_id", "drive_status"),
        Index("ix_photos_share", "share_id", postgresql_where=text("share_id IS NOT NULL")),
        CheckConstraint("(order_id IS NULL) <> (share_id IS NULL)", name="order_or_share"),
    )


class DriveFolder(UUIDPrimaryKey, Timestamps, Base):
    """A Drive folder this app created for a booking or function folder, in one Google account.
    `key` is "order:<id>" or "folder:<id>", unique per connection, so each account gets its own."""

    __tablename__ = "drive_folders"
    __table_args__ = (UniqueConstraint("connection_id", "key"),)

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"), index=True)
    connection_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("drive_connections.id", ondelete="CASCADE"))
    key: Mapped[str] = mapped_column(String(80))
    drive_folder_id: Mapped[str] = mapped_column(String(128))
