import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, ForeignKey, Integer, String, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, Timestamps, UUIDPrimaryKey


class Plan(UUIDPrimaryKey, Timestamps, Base):
    """A subscription plan. Prices are set by the platform admin, never hardcoded; a plan with
    no price or no Razorpay plan id isn't on sale."""

    __tablename__ = "plans"

    code: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(80))
    description: Mapped[str | None] = mapped_column(String(300))
    price_paise: Mapped[int | None] = mapped_column(BigInteger)  # before GST
    interval: Mapped[str] = mapped_column(String(10), default="year")  # month | year
    razorpay_plan_id: Mapped[str | None] = mapped_column(String(60))
    max_active_events: Mapped[int | None] = mapped_column(Integer)  # None = unlimited
    ai_events_included: Mapped[int] = mapped_column(Integer, default=0)
    gallery_days: Mapped[int] = mapped_column(Integer, default=365)
    # Entitlements, set per plan by the platform admin (never hardcoded): feature key -> included,
    # and limit key -> count (null = unlimited). Keys are listed in subscriptions/entitlements.py.
    features: Mapped[dict[str, bool]] = mapped_column(JSONB, default=dict, server_default=text("'{}'"))
    limits: Mapped[dict[str, int | None]] = mapped_column(JSONB, default=dict, server_default=text("'{}'"))
    # True while the price is a seeded placeholder: production won't sell it (pricing is open).
    price_placeholder: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    is_public: Mapped[bool] = mapped_column(default=True, server_default=text("true"))
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


class AiPack(UUIDPrimaryKey, Timestamps, Base):
    """A one-time purchase of AI event credits (face matching for N weddings)."""

    __tablename__ = "ai_packs"

    code: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(80))
    events: Mapped[int] = mapped_column(Integer)
    # "spotlight": `events` Spotlight event credits. "assistant": `events` AI credits (model calls),
    # added to the studio's non-expiring add-on balance.
    kind: Mapped[str] = mapped_column(String(20), default="spotlight", server_default=text("'spotlight'"))
    price_paise: Mapped[int | None] = mapped_column(BigInteger)
    price_placeholder: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    is_public: Mapped[bool] = mapped_column(default=True, server_default=text("true"))


class Subscription(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "subscriptions"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"), unique=True)
    plan_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("plans.id", ondelete="RESTRICT"))
    status: Mapped[str] = mapped_column(String(12))  # trialing | active | past_due | cancelled
    trial_ends_at: Mapped[datetime | None]
    current_period_end: Mapped[datetime | None]  # None on a free plan (no renewal)
    # The Razorpay subscription that renews this plan. Checkouts in progress live in
    # SubscriptionCheckout, so an abandoned checkout never replaces it.
    razorpay_subscription_id: Mapped[str | None] = mapped_column(String(60), unique=True)
    ai_credits: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    # Bought (or admin-given) AI credits for model calls. They never expire and are spent only once
    # the plan's monthly AI credits are used up. Not the Spotlight `ai_credits` above.
    ai_addon_credits: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    # Bought weddings (the 20-more-weddings pack), used after the plan's yearly weddings; never expire.
    extra_weddings: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    # The plan the next Razorpay charge pays for (chosen during a trial, or a change at period end).
    pending_plan_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("plans.id", ondelete="SET NULL"))
    # Renewal stopped: access runs to current_period_end, then scheduled_plan_id (Free) or nothing.
    cancel_at_period_end: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    # A free plan that takes over without a payment when the trial or paid period ends.
    scheduled_plan_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("plans.id", ondelete="SET NULL"))
    # After a failed renewal: the studio keeps access until then while Razorpay retries.
    grace_ends_at: Mapped[datetime | None]
    # Feature keys bought as add-ons on top of the plan (e.g. the document builder on Basic).
    addons: Mapped[list[str]] = mapped_column(JSONB, default=list, server_default=text("'[]'"))


class SubscriptionCheckout(UUIDPrimaryKey, Base):
    """One Razorpay subscription checkout. It replaces the studio's live subscription only once
    paid (signature verified or webhook), so abandoned checkouts change nothing."""

    __tablename__ = "subscription_checkouts"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"), index=True)
    plan_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("plans.id", ondelete="RESTRICT"))
    razorpay_subscription_id: Mapped[str] = mapped_column(String(60), unique=True)
    kind: Mapped[str] = mapped_column(String(10))  # new | trial | upgrade | change
    start_at: Mapped[datetime | None]  # first plan charge; None = at checkout
    upfront_paise: Mapped[int] = mapped_column(BigInteger, default=0, server_default=text("0"))  # incl. GST
    upfront_gst_paise: Mapped[int] = mapped_column(BigInteger, default=0, server_default=text("0"))
    status: Mapped[str] = mapped_column(String(10), default="created")  # created | done
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    completed_at: Mapped[datetime | None]


class PlatformPayment(UUIDPrimaryKey, Base):
    """A payment from a studio to the platform (subscription charge or AI pack)."""

    __tablename__ = "platform_payments"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(12))  # subscription | upgrade | ai_pack
    reference_id: Mapped[uuid.UUID | None]  # plan or pack id
    razorpay_order_id: Mapped[str | None] = mapped_column(String(60), unique=True)
    razorpay_payment_id: Mapped[str | None] = mapped_column(String(60), unique=True)
    amount_paise: Mapped[int] = mapped_column(BigInteger)  # including GST
    gst_paise: Mapped[int] = mapped_column(BigInteger, default=0)
    status: Mapped[str] = mapped_column(String(12))  # created | captured | failed | refunded
    invoice_number: Mapped[str | None] = mapped_column(String(30), unique=True)
    refunded_paise: Mapped[int] = mapped_column(BigInteger, default=0, server_default=text("0"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    captured_at: Mapped[datetime | None]


class PaymentEvent(UUIDPrimaryKey, Base):
    """Every Razorpay webhook, stored once (unique event id) so replays are no-ops (ADR 0011)."""

    __tablename__ = "payment_events"

    provider: Mapped[str] = mapped_column(String(20))
    event_id: Mapped[str] = mapped_column(String(80))
    event_type: Mapped[str] = mapped_column(String(60))
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    processed_at: Mapped[datetime | None]
    error: Mapped[str | None] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    __table_args__ = (UniqueConstraint("provider", "event_id"),)


class InvoiceCounter(Base):
    """Platform GST invoice numbering per financial year (e.g. PLT/2026-27/0001)."""

    __tablename__ = "platform_invoice_counters"

    financial_year: Mapped[str] = mapped_column(String(9), primary_key=True)
    next_number: Mapped[int] = mapped_column(Integer, default=1)


class UsageCounter(Base):
    """Monthly use of a metered limit (automatic WhatsApp messages, Fill with AI) per studio."""

    __tablename__ = "usage_counters"

    studio_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("studios.id", ondelete="CASCADE"), primary_key=True
    )
    metric: Mapped[str] = mapped_column(String(40), primary_key=True)
    period: Mapped[str] = mapped_column(String(7), primary_key=True)  # YYYY-MM in the studio's time zone
    used: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
