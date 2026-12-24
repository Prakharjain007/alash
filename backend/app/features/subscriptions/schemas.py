import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

ChangeKind = Literal["trial", "new", "upgrade", "change", "free", "current"]


class PlanOut(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    description: str | None
    price_paise: int | None  # before GST
    gst_paise: int | None
    interval: str
    max_active_events: int | None  # None = unlimited
    ai_events_included: int
    gallery_days: int
    price_placeholder: bool  # seeded placeholder, not a decided price
    on_sale: bool
    features: list[str]  # feature keys the plan includes (subscriptions/entitlements.py)
    coming_soon: list[str] = Field(
        default_factory=list, description="Features this plan will include once built; never sold as included"
    )
    limits: dict[str, int | None]  # limit key -> count; null = unlimited


class LimitUsage(BaseModel):
    key: str
    allowed: int | None  # null = unlimited
    used: int  # this month for monthly limits, the last 12 months for yearly ones


class EntitlementsOut(BaseModel):
    """What the studio's plan (plus add-ons) includes, for locked states and limit meters. The
    server enforces; this only draws."""

    features: list[str]
    addons: list[str]
    limits: list[LimitUsage]


class PackOut(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    events: int
    kind: str = Field(default="spotlight", description="spotlight, weddings or assistant (AI credits)")
    price_paise: int | None
    gst_paise: int | None
    price_placeholder: bool
    on_sale: bool


class PlanRef(BaseModel):
    code: str
    name: str


class AiCreditsOut(BaseModel):
    """AI credits (one per model call) for the usage bar in the assistant and on the plan page."""

    used: int = Field(description="Monthly credits used this calendar month")
    monthly_limit: int | None = Field(description="The plan's monthly credits; null = unlimited")
    addon_balance: int = Field(
        description="Bought or given credits, spent after the monthly ones; never expire"
    )
    resets_on: date = Field(description="When the monthly credits start again (studio time zone)")
    can_buy_addon: bool
    addon_pack: PackOut | None = Field(description="The pack to buy when they run out, if the plan allows")
    upgrade_to: PlanRef | None = Field(description="The next plan with more monthly credits")


class CatalogueOut(BaseModel):
    """The public plan catalogue for the marketing site's pricing page (no studio needed)."""

    plans: list[PlanOut]
    packs: list[PackOut]
    trial_days: int


class SubscriptionOut(BaseModel):
    plan: PlanOut
    # trialing | active | past_due | cancelled | expired (no access: choose a plan)
    status: str
    trial_ends_at: datetime | None
    trial_days: int
    current_period_end: datetime | None
    grace_ends_at: datetime | None
    cancel_at_period_end: bool
    can_cancel: bool  # a Razorpay renewal (or a plan chosen for after the trial) can be stopped
    renews_with: PlanOut | None  # the plan the next charge pays for, when it differs or is pending
    scheduled_plan: PlanOut | None  # a free plan that takes over when the trial or period ends
    ai_credits: int
    active_events: int
    entitlements: EntitlementsOut
    payments_configured: bool
    razorpay_key_id: str | None
    plans: list[PlanOut]
    packs: list[PackOut]


class ChangeQuoteOut(BaseModel):
    """What choosing a plan would do, computed by the same code as checkout."""

    plan: PlanOut
    kind: ChangeKind
    payment_required: bool
    charge_now_paise: int  # including GST; 0 when checkout only authorises the mandate
    charge_now_gst_paise: int
    recurring_paise: int  # each renewal, including GST
    starts_at: datetime  # when the plan's limits apply
    first_charge_at: datetime | None  # first full plan charge; None for a free plan
    warnings: list[str]


class CheckoutOut(BaseModel):
    name: str
    payment_required: bool = True
    key_id: str | None = None
    subscription_id: str | None = None
    order_id: str | None = None
    amount_paise: int | None = None


class PlanCheckoutIn(BaseModel):
    plan_code: str


class PackCheckoutIn(BaseModel):
    pack_code: str


class VerifyIn(BaseModel):
    razorpay_payment_id: str
    razorpay_signature: str
    razorpay_subscription_id: str | None = None
    razorpay_order_id: str | None = None


class PlatformPaymentOut(BaseModel):
    id: uuid.UUID
    kind: str  # subscription | upgrade | ai_pack
    amount_paise: int
    gst_paise: int
    status: str
    invoice_number: str | None
    created_at: datetime
