import uuid
from typing import Any

from sqlalchemy import ForeignKey, Index, String, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, Timestamps, UUIDPrimaryKey


class GuestBrand(UUIDPrimaryKey, Timestamps, Base):
    """How the guest face-search pages look (owner request 2026-12-08).

    One row per studio with `gallery_id` empty is the studio's look; a row with a gallery is that event's
    own look. An event without a row uses the studio's; a studio without one keeps the event's colour
    theme. `look` is a validated `schemas.GuestLook`; images are keys in storage (WebP we made).
    """

    __tablename__ = "guest_brands"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"))
    gallery_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("galleries.id", ondelete="CASCADE"), unique=True
    )
    look: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"))
    cover_key: Mapped[str | None] = mapped_column(String(300))
    logo_key: Mapped[str | None] = mapped_column(String(300))

    __table_args__ = (
        # one studio-level look per studio
        Index(
            "uq_guest_brands_studio_default",
            "studio_id",
            unique=True,
            postgresql_where=text("gallery_id IS NULL"),
        ),
    )
