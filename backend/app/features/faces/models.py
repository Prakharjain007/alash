import uuid
from datetime import datetime

from sqlalchemy import (
    Float,
    ForeignKey,
    Index,
    LargeBinary,
    SmallInteger,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, UUIDPrimaryKey


class Face(UUIDPrimaryKey, Base):
    """A faceprint detected in a booking photo. Biometric data: event-scoped, deleted on expiry.

    The embedding is L2-normalised float16 bytes (1 KB for 512-d), searched per event in memory
    (ADR 0012); pgvector replaces this when events outgrow it.
    """

    __tablename__ = "faces"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"))
    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"))
    photo_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("photos.id", ondelete="CASCADE"), index=True)
    box: Mapped[list[float]] = mapped_column(JSONB)  # x, y, w, h as fractions of the image
    score: Mapped[float] = mapped_column(Float)
    quality: Mapped[float] = mapped_column(Float, default=1.0, server_default="1")
    # False = small/blurry/low quality: the face may only appear under "Maybe you"
    matchable: Mapped[bool] = mapped_column(default=True, server_default="true")
    embedding: Mapped[bytes] = mapped_column(LargeBinary)
    model: Mapped[str] = mapped_column(String(40))
    person_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("people.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    __table_args__ = (Index("ix_faces_order_model", "order_id", "model"),)


class Person(UUIDPrimaryKey, Base):
    """A cluster of faces in one booking (the people view). Names are optional, added by the studio."""

    __tablename__ = "people"

    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), index=True)
    name: Mapped[str | None] = mapped_column(String(120))
    face_count: Mapped[int] = mapped_column(default=0)
    photo_count: Mapped[int] = mapped_column(default=0)
    is_vip: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    cover_face_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("faces.id", ondelete="SET NULL", use_alter=True)
    )


class Guest(UUIDPrimaryKey, Base):
    """A wedding guest who signed in to find their photos. Holds no biometric data."""

    __tablename__ = "guests"

    gallery_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("galleries.id", ondelete="CASCADE"), index=True)
    name: Mapped[str | None] = mapped_column(String(120))
    phone: Mapped[str | None] = mapped_column(String(20))
    email: Mapped[str | None] = mapped_column(String(254))
    google_sub: Mapped[str | None] = mapped_column(String(255))
    # A mobile the guest typed on the details form without a WhatsApp code (never used to send).
    contact_phone: Mapped[str | None] = mapped_column(String(20))
    # "The studio may contact me": the guest's own tick on the details form
    may_contact: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    details_at: Mapped[datetime | None]  # when the guest answered the details form
    consent_at: Mapped[datetime | None]
    consent_version: Mapped[str | None] = mapped_column(String(20))
    last_match_at: Mapped[datetime | None]
    ready_email: Mapped[str | None] = mapped_column(String(254))
    delivered_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    __table_args__ = (
        UniqueConstraint("gallery_id", "phone"),
        UniqueConstraint("gallery_id", "google_sub"),
    )


class GuestMatch(UUIDPrimaryKey, Base):
    """A photo found for a guest. Tier 'sure' = Your photos; 'maybe' = Maybe you.
    `face_id` points at the matched faceprint (which already exists for the event)."""

    __tablename__ = "guest_matches"

    guest_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("guests.id", ondelete="CASCADE"))
    photo_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("photos.id", ondelete="CASCADE"))
    face_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("faces.id", ondelete="SET NULL"))
    tier: Mapped[str] = mapped_column(String(8))  # sure | maybe
    score: Mapped[float] = mapped_column(Float)
    confirmed: Mapped[bool] = mapped_column(default=False)  # "This is me"
    rejected: Mapped[bool] = mapped_column(default=False)  # "Not me"
    rank: Mapped[int] = mapped_column(SmallInteger, default=0)

    __table_args__ = (UniqueConstraint("guest_id", "photo_id"),)
