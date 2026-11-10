"""Request and response models for the platform super-admin console."""

import uuid
from datetime import datetime
from typing import Annotated, Any

from pydantic import BaseModel, Field, StringConstraints


class Overview(BaseModel):
    studios: int
    paying: int
    trialing: int
    suspended: int
    photos: int
    faces: int
    guests: int
    messages_30d: int
    revenue_30d_paise: int


class StudioRow(BaseModel):
    id: uuid.UUID
    name: str
    owner_email: str | None
    plan: str
    status: str
    trial_ends_at: datetime | None
    ai_credits: int
    photos: int
    suspended: bool
    created_at: datetime


class StudioPatch(BaseModel):
    suspended: bool | None = None
    plan_code: str | None = None
    extend_days: Annotated[int, Field(ge=1, le=365)] | None = None
    add_ai_credits: Annotated[int, Field(ge=1, le=1000)] | None = None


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
    sort_order: int = 0


class PackIn(BaseModel):
    code: Annotated[str, StringConstraints(pattern=r"^[a-z0-9_]{2,40}$")]
    name: Annotated[str, StringConstraints(min_length=1, max_length=80)]
    events: Annotated[int, Field(ge=1)]
    price_paise: Annotated[int, Field(ge=0)] | None = None
    is_public: bool = True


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


class UsageDay(BaseModel):
    day: str
    photos: int
    faces: int
    messages: int


class Usage(BaseModel):
    days: list[UsageDay]
    photos_total: int
    storage_gb_estimate: float
    monthly_cost_estimate_paise: int
    cost_breakdown_paise: dict[str, int]


class AuditRow(BaseModel):
    when: datetime
    action: str
    studio_id: uuid.UUID | None
    actor_user_id: uuid.UUID | None
    entity_type: str | None
    data: dict[str, Any]
