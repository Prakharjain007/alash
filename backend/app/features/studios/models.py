import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.permissions import Role
from app.database.base import Base, Timestamps, UUIDPrimaryKey
from app.features.auth.models import User


class Studio(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "studios"

    name: Mapped[str] = mapped_column(String(120))
    logo_key: Mapped[str | None] = mapped_column(String(300))
    brand_color: Mapped[str | None] = mapped_column(String(7))  # "#RRGGBB"
    phone: Mapped[str | None] = mapped_column(String(20))
    email: Mapped[str | None] = mapped_column(String(254))
    address: Mapped[str | None] = mapped_column(String(300))
    city: Mapped[str | None] = mapped_column(String(80))
    website: Mapped[str | None] = mapped_column(String(300))
    instagram: Mapped[str | None] = mapped_column(String(300))
    facebook: Mapped[str | None] = mapped_column(String(300))
    youtube: Mapped[str | None] = mapped_column(String(300))
    whatsapp: Mapped[str | None] = mapped_column(String(20))  # +91 number clients can message
    # Any other accounts the studio wants shown: [{"label": "Pinterest", "url": "https://..."}]
    other_links: Mapped[list[dict[str, str]]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'::jsonb")
    )
    # Sets the currency, phone code, tax style and default time zone (app/core/region.py).
    country: Mapped[str] = mapped_column(String(2), default="IN", server_default="IN")
    # The studio's one QR code (/s/<qr_code>): lists its events that opted in. Made on first use.
    qr_code: Mapped[str | None] = mapped_column(String(8), unique=True)
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Kolkata", server_default="Asia/Kolkata")
    onboarding_completed_at: Mapped[datetime | None]
    billing_passcode_hash: Mapped[str | None] = mapped_column(String(255))
    # New enquiries (Enquire button) are also sent to the studio's WhatsApp number. Off by default:
    # each one is a paid template message and the enquiry already reaches Leads and the bell.
    lead_whatsapp_alerts: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    # Billing setting: marking a booking as booked creates its invoice, which then follows the
    # booking total and collects the booking's payments.
    auto_invoice_on_booking: Mapped[bool] = mapped_column(default=True, server_default=text("true"))
    # Solo mode: a one-person studio doesn't see team and crew tools until it switches them on (or
    # someone joins). New studios start in it; studios made before it existed keep everything.
    solo_mode: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    suspended_at: Mapped[datetime | None]
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    __table_args__ = (CheckConstraint("country IN ('IN', 'US')", name="country_supported"),)


class MembershipStatus(StrEnum):
    ACTIVE = "active"
    REMOVED = "removed"


class Membership(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "memberships"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    role: Mapped[Role] = mapped_column(String(20))
    status: Mapped[MembershipStatus] = mapped_column(
        String(20), default=MembershipStatus.ACTIVE, server_default=MembershipStatus.ACTIVE.value
    )

    user: Mapped[User] = relationship(lazy="raise")

    __table_args__ = (UniqueConstraint("studio_id", "user_id"),)


class Invitation(UUIDPrimaryKey, Base):
    __tablename__ = "invitations"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"))
    email: Mapped[str] = mapped_column(String(254))
    role: Mapped[Role] = mapped_column(String(20))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    invited_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(server_default=text("now()"))
    expires_at: Mapped[datetime]
    accepted_at: Mapped[datetime | None]
    accepted_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    revoked_at: Mapped[datetime | None]

    __table_args__ = (
        Index("ix_invitations_studio_created", "studio_id", "created_at"),
        # Only one open invitation per email per studio.
        Index(
            "uq_invitations_open_email",
            "studio_id",
            "email",
            unique=True,
            postgresql_where=text("accepted_at IS NULL AND revoked_at IS NULL"),
        ),
    )
