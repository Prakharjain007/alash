"""Request and response models for the platform super-admin console."""

import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field, StringConstraints, field_validator

from app.features.subscriptions.entitlements import Feature, Limit, clean_features, clean_limits


class Attention(BaseModel):
    """Things the platform owner should act on; each links to a Studios filter."""

    trials_ending: int  # trial ends within 7 days: follow up to convert
    past_due: int  # renewal payment failed
    drive_issue: int  # a studio Drive connection expired or was revoked: uploads can't reach Drive
    webhooks_failed_7d: int  # Razorpay events that couldn't be applied


class Overview(BaseModel):
    studios: int
    paying: int
    trialing: int
    suspended: int
    new_30d: int
    active_30d: int  # studios with any studio action in the last 30 days
    revenue_30d_paise: int
    attention: Attention


StudioFilter = Literal["trial", "trial_ending", "paying", "past_due", "suspended", "drive_issue"]


class StudioRow(BaseModel):
    id: uuid.UUID
    name: str
    city: str | None
    owner_name: str | None
    owner_email: str | None
    plan: str
    status: str
    trial_ends_at: datetime | None
    current_period_end: datetime | None
    ai_credits: int
    ai_addon_credits: int = 0  # bought or given AI credits for model calls, never expire
    extra_weddings: int = 0  # bought or given weddings beyond the plan's yearly ones, never expire
    addons: list[str] = Field(default_factory=list)  # feature keys bought on top of the plan
    photos: int
    suspended: bool
    drive_issue: bool
    last_active_at: datetime | None
    created_at: datetime


class DriveAccount(BaseModel):
    email: str | None
    status: str
    is_default: bool


class StudioUsage(BaseModel):
    team: int
    bookings: int
    upcoming_functions: int
    live_galleries: int
    guests: int
    storage_gb_estimate: float


class StudioDetail(BaseModel):
    studio: StudioRow
    owner_phone: str | None
    studio_phone: str | None
    studio_email: str | None
    usage: StudioUsage
    drives: list[DriveAccount]
    recent: list[AuditRow]


class StudioPatch(BaseModel):
    suspended: bool | None = None
    plan_code: str | None = None
    extend_days: Annotated[int, Field(ge=1, le=365)] | None = None
    add_ai_credits: Annotated[int, Field(ge=1, le=1000)] | None = None
    add_assistant_credits: Annotated[int, Field(ge=1, le=10000)] | None = Field(
        default=None, description="Adds non-expiring AI credits (model calls) to the studio's add-on balance"
    )
    add_weddings: Annotated[int, Field(ge=1, le=1000)] | None = Field(
        default=None, description="Adds non-expiring weddings beyond the plan's yearly weddings"
    )
    addons: list[Feature] | None = Field(
        default=None, description="Replaces the studio's add-ons: features it gets on top of its plan"
    )


class PlanIn(BaseModel):
    code: Annotated[str, StringConstraints(pattern=r"^[a-z0-9_]{2,40}$")]
    name: Annotated[str, StringConstraints(min_length=1, max_length=80)]
    description: str | None = None
    price_paise: Annotated[int, Field(ge=0)] | None = None
    interval: Annotated[str, StringConstraints(pattern="^(month|year)$")] = "year"
    razorpay_plan_id: str | None = None
    max_active_events: Annotated[int, Field(ge=1)] | None = None
    ai_events_included: Annotated[int, Field(ge=0)] = 0
    gallery_days: Annotated[int, Field(ge=1)] = 365
    is_public: bool = True
    sort_order: int = 0  # display order, and the order upgrade prompts suggest plans in
    # Entitlements: every feature key -> included; every limit key -> count (null = unlimited).
    features: dict[str, bool] = Field(default_factory=dict)
    limits: dict[str, Annotated[int, Field(ge=0)] | None] = Field(default_factory=dict)

    @field_validator("features", mode="before")
    @classmethod
    def _features(cls, value: dict[str, Any] | None) -> dict[str, bool]:
        unknown = set(value or {}) - {f.value for f in Feature}
        if unknown:
            raise ValueError(f"Unknown features: {', '.join(sorted(unknown))}")
        return clean_features(value)

    @field_validator("limits", mode="before")
    @classmethod
    def _limits(cls, value: dict[str, Any] | None) -> dict[str, int | None]:
        unknown = set(value or {}) - {k.value for k in Limit}
        if unknown:
            raise ValueError(f"Unknown limits: {', '.join(sorted(unknown))}")
        if any(v is not None and int(v) < 0 for v in (value or {}).values()):
            raise ValueError("Limits can't be negative")
        return clean_limits(value)


class PackIn(BaseModel):
    code: Annotated[str, StringConstraints(pattern=r"^[a-z0-9_]{2,40}$")]
    name: Annotated[str, StringConstraints(min_length=1, max_length=80)]
    events: Annotated[int, Field(ge=1)]
    price_paise: Annotated[int, Field(ge=0)] | None = None
    is_public: bool = True
    kind: Literal["spotlight", "weddings", "assistant"] = Field(
        default="spotlight",
        description="spotlight: Spotlight event credits; weddings: more weddings; assistant: AI credits",
    )


class PaymentRow(BaseModel):
    id: uuid.UUID
    studio_name: str
    kind: str
    amount_paise: int
    refunded_paise: int
    status: str
    invoice_number: str | None
    razorpay_payment_id: str | None
    created_at: datetime


class RefundIn(BaseModel):
    amount_paise: Annotated[int, Field(gt=0)]


class Usage(BaseModel):
    photos_total: int
    storage_gb_estimate: float
    monthly_cost_estimate_paise: int
    cost_breakdown_paise: dict[str, int]


class AuditRow(BaseModel):
    when: datetime
    action: str
    studio_id: uuid.UUID | None
    studio_name: str | None
    actor_user_id: uuid.UUID | None
    actor_email: str | None
    entity_type: str | None
    data: dict[str, Any]


StudioDetail.model_rebuild()


class MonthValue(BaseModel):
    month: str  # YYYY-MM, in UTC
    value: int


class PlanMix(BaseModel):
    code: str
    name: str
    price_paise: int | None
    interval: str
    active: int
    trialing: int
    past_due: int
    cancelled: int


class AiUsage(BaseModel):
    assistant_questions_30d: int
    faces_indexed_30d: int
    guests_matched_30d: int
    ai_credits_left: int  # across every studio


class StudioActivity(BaseModel):
    id: uuid.UUID
    name: str
    plan: str
    status: str
    signed_up_at: datetime
    actions_30d: int  # audited studio actions in 30 days
    bookings_30d: int
    photos_30d: int
    assistant_30d: int
    last_active_at: datetime | None


class Insights(BaseModel):
    """The platform owner's business view: revenue, plans, AI usage and which studios struggle."""

    revenue_total_paise: int
    revenue_by_month: list[MonthValue] = Field(description="Last 12 months, oldest first, after refunds")
    signups_by_month: list[MonthValue]
    plans: list[PlanMix]
    ai: AiUsage
    top_studios: list[StudioActivity]
    least_active: list[StudioActivity] = Field(
        description="Studios at least 14 days old, not suspended, with the least work in 30 days"
    )
    open_questions: int
