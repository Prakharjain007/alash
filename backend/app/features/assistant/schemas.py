"""Shared assistant request, proposal and provider response contracts."""

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr, model_validator

from app.features.billing.models import ExpenseCategory, PaymentMethod
from app.features.billing.schemas import Paise, PlanItemIn
from app.features.bookings.deliverables import Status
from app.features.bookings.schemas import FunctionName, Title
from app.features.clients.schemas import City, Company, Name
from app.features.crm.models import TaskPriority
from app.features.crm.service import EnquiryIn
from app.features.packages.schemas import Money, PackageIn, ServiceIn
from app.features.team.schemas import InvitationCreate

Language = Literal[
    "auto", "en", "hi", "ta", "te", "kn", "ml", "hinglish", "tanglish", "tenglish", "kanglish", "manglish"
]
SpeechLanguage = Literal["auto", "en", "hi", "hi-to-en", "ta", "te", "kn", "ml"]


class ChatInput(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    language: Language = "auto"
    image: str | None = Field(
        default=None,
        max_length=11_000_000,
        description=(
            "Base64 PNG or JPEG of a payment screenshot or photo. The assistant reads the amount, date, "
            "method and reference from it; the image itself is not kept."
        ),
    )


class ApplyInput(BaseModel):
    token: str = Field(min_length=1, max_length=8192)


class Transcript(BaseModel):
    text: str


class Edit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    client_id: uuid.UUID
    field: Literal["city", "company"]
    value: str = Field(min_length=1, max_length=160)


class NewClient(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["client"]
    name: Name
    city: City | None = None
    company: Company | None = None


class NewTask(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    kind: Literal["task"]
    name: str = Field(min_length=1, max_length=200)
    priority: TaskPriority = TaskPriority.NORMAL


class NewLead(EnquiryIn):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["lead"]


class NewService(ServiceIn):
    model_config = ConfigDict(extra="forbid")
    operation: Literal["service"]


class NewPackage(PackageIn):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["package"]
    price_paise: Money


class NewBooking(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["booking"]
    title: Title
    function_name: FunctionName | None = None
    event_date: date
    total_amount_paise: int = Field(ge=0, le=100_000_000_00)
    client_id: uuid.UUID | None = None
    lead_id: uuid.UUID | None = None
    expected_lead_client_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def validate_target(self) -> NewBooking:
        if (self.client_id is None) == (self.lead_id is None):
            raise ValueError("Choose one client or one lead")
        return self


class RecordPayment(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["payment"]
    order_id: uuid.UUID
    amount_paise: Paise
    method: PaymentMethod
    paid_on: date


class RecordExpense(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["expense"]
    order_id: uuid.UUID
    amount_paise: Paise
    category: ExpenseCategory
    method: PaymentMethod
    spent_on: date
    notes: str | None = Field(default=None, max_length=500)


class BlockDate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["date block"]
    day: date
    note: str | None = Field(default=None, max_length=120)


class ShareByWhatsApp(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["WhatsApp draft"]
    document: Literal["quote", "invoice"]
    number: str = Field(min_length=1, max_length=40)
    target_id: uuid.UUID | None = None
    expected_updated_at: datetime | None = None
    recipient_updated_at: datetime | None = None


class InviteMember(InvitationCreate):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["team invitation"]


class AssignCrew(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["crew assignment"]
    order_id: uuid.UUID
    function_name: str = Field(min_length=1, max_length=120)
    crew_name: str = Field(min_length=1, max_length=120)
    function_id: uuid.UUID | None = None
    function_revision: datetime | None = None
    crew_id: uuid.UUID | None = None
    crew_revision: datetime | None = None


class AddPaymentPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["payment plan"]
    order_id: uuid.UUID
    items: list[PlanItemIn] = Field(min_length=1, max_length=6)


class UpdateCataloguePrice(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["catalogue price"]
    item: Literal["package", "service"]
    name: str = Field(min_length=1, max_length=120)
    price_paise: Money
    expected_price_paise: Money | None = None
    target_id: uuid.UUID | None = None
    expected_updated_at: datetime | None = None


class UpdateDelivery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["delivery status"]
    order_id: uuid.UUID
    deliverable_name: str = Field(min_length=1, max_length=120)
    status: Status
    target_id: uuid.UUID | None = None
    expected_updated_at: datetime | None = None


Creation = (
    NewClient
    | NewTask
    | NewLead
    | NewPackage
    | NewService
    | NewBooking
    | RecordPayment
    | RecordExpense
    | BlockDate
    | ShareByWhatsApp
    | InviteMember
    | AssignCrew
    | AddPaymentPlan
    | UpdateCataloguePrice
    | UpdateDelivery
)


class Draft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    answer: str = Field(min_length=1, max_length=3000)
    edit: Edit | None = None
    create: Creation | None = None


class AssistantIntent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    lookup: (
        Literal[
            "client_count",
            "client",
            "bookings_this_month",
            "bookings_last_month",
            "upcoming",
            "tasks",
            "leads",
            "deliveries",
            "availability",
            "overdue",
            "analysis",
            "unsupported",
        ]
        | None
    ) = None
    argument: str | None = Field(default=None, min_length=1, max_length=120)
    edit: Edit | None = None
    create: Creation | None = None

    @model_validator(mode="after")
    def one_intent(self) -> AssistantIntent:
        if sum(value is not None for value in (self.lookup, self.edit, self.create)) != 1:
            raise ValueError("Choose exactly one intent")
        if (self.lookup in ("client", "availability")) != (self.argument is not None):
            raise ValueError("This lookup requires exactly the expected argument")
        return self


class GroundedDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    answer: str = Field(min_length=1, max_length=3000)
    sources: list[int] = Field(max_length=8)


class Change(BaseModel):
    field: str
    before: str | None
    after: str


class Proposal(BaseModel):
    token: str
    changes: list[Change]
    summary: str


class ActionOut(BaseModel):
    id: uuid.UUID
    summary: str
    status: Literal["pending", "applied", "expired", "failed", "discarded"]
    expires_at: datetime
    audit_id: uuid.UUID | None = None
    proposal: Proposal | None = None
    choices: list[ProposalChoice] = Field(default_factory=list)


class ChatLink(BaseModel):
    label: str
    url: str


class ProposalChoice(BaseModel):
    label: str
    proposal: Proposal


class ChatResponse(BaseModel):
    _keep_in_history: bool = PrivateAttr(default=True)
    answer: str
    route: Literal["direct", "intent", "analysis", "legacy", "unknown"] | None = None
    action_id: uuid.UUID | None = None
    proposal: Proposal | None = None
    links: list[ChatLink] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)
    choices: list[ProposalChoice] = Field(default_factory=list)
    payment_id: uuid.UUID | None = Field(
        default=None, description="Set when applying recorded a payment, so its proof can be attached"
    )


class ExchangeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    question: str
    answer: str
    actions: list[ActionOut] = Field(default_factory=list)


class BrowserTiming(BaseModel):
    route: Literal["direct", "intent", "analysis", "legacy", "unknown"]
    duration_ms: float = Field(ge=0, le=300_000, allow_inf_nan=False)
