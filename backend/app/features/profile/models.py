"""The studio's public page: a one-page profile with an enquiry form that creates a lead."""

import uuid
from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, ForeignKey, SmallInteger, String, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class StudioProfile(Base):
    """One per studio. Unpublished until the studio switches it on."""

    __tablename__ = "studio_profiles"

    studio_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("studios.id", ondelete="CASCADE"), primary_key=True
    )
    slug: Mapped[str] = mapped_column(String(40), unique=True)
    published: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    headline: Mapped[str | None] = mapped_column(String(120))
    about: Mapped[str | None] = mapped_column(Text)
    service_area: Mapped[str | None] = mapped_column(String(200))
    # Price-list lines shown on the page, in this order (ids of studio_services).
    service_ids: Mapped[list[str]] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))
    show_prices: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    show_availability: Mapped[bool] = mapped_column(default=True, server_default=text("true"))
    daily_capacity: Mapped[int] = mapped_column(SmallInteger, default=1, server_default=text("1"))
    # Bookable time slots: [{"id", "name", "start": "HH:MM", "end": "HH:MM", "capacity"}]. An end before
    # the start runs past midnight. Empty: whole days only.
    slots: Mapped[list[dict[str, object]]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'::jsonb")
    )
    # [{"key": storage key, "caption": str | None}], at most 12, under studios/<id>/profile/.
    photos: Mapped[list[dict[str, str | None]]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'::jsonb")
    )
    # [{"name", "event", "text", "rating"}]: reviews the studio collected and chose to show.
    reviews: Mapped[list[dict[str, object]]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'::jsonb")
    )
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())

    __table_args__ = (CheckConstraint("daily_capacity BETWEEN 1 AND 20", name="capacity_range"),)


class ProfileVisit(Base):
    """Daily counts per channel link, for the enquiry funnel: page opens and form starts.
    Submissions are the leads themselves (source "profile", source_ref = channel)."""

    __tablename__ = "profile_visits"

    studio_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("studios.id", ondelete="CASCADE"), primary_key=True
    )
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    via: Mapped[str] = mapped_column(String(20), primary_key=True)
    opens: Mapped[int] = mapped_column(default=0, server_default=text("0"))
    starts: Mapped[int] = mapped_column(default=0, server_default=text("0"))


class FamilyReview(Base):
    """A review the family left on their booking's tracking page after delivery (M3, 2026-12-11).
    Never public until the studio approves it; approving copies it into the page's reviews."""

    __tablename__ = "family_reviews"

    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), primary_key=True)
    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    rating: Mapped[int] = mapped_column(SmallInteger)
    text: Mapped[str | None] = mapped_column(String(600))
    status: Mapped[str] = mapped_column(String(10), default="pending", server_default="pending")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        CheckConstraint("rating BETWEEN 1 AND 5", name="rating_range"),
        CheckConstraint("status IN ('pending', 'approved', 'hidden')", name="status_valid"),
    )
