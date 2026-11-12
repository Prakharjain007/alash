import uuid
from datetime import date, datetime, time
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, model_validator

from app.core.permissions import Role
from app.features.auth.schemas import Phone
from app.features.billing.models import PaymentMethod
from app.features.bookings.models import OrderStatus

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=160)]
FunctionName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Venue = Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)]
Notes = Annotated[str, StringConstraints(strip_whitespace=True, max_length=5000)]
Paise = Annotated[int, Field(ge=0, le=100_000_000_00)]  # up to ₹10 crore
IdList = Annotated[list[uuid.UUID], Field(max_length=30)]


def _unique(ids: list[uuid.UUID]) -> list[uuid.UUID]:
    return list(dict.fromkeys(ids))


class ContactIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    phone: Phone
    relation: Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)] | None = None


class FunctionIn(BaseModel):
    name: FunctionName
    event_date: date | None = Field(default=None, description="Leave empty while the date is to be decided")
    date_tentative: bool = Field(default=False, description="The date is pencilled in, not fixed")
    start_time: time | None = None
    end_time: time | None = None
    venue: Venue | None = None
    notes: Notes | None = None
    crew_ids: IdList = Field(default_factory=list)
    staff_ids: IdList = Field(default_factory=list, description="Membership IDs of studio team members")

    @model_validator(mode="after")
    def _check(self) -> FunctionIn:
        if self.start_time and self.end_time and self.end_time <= self.start_time:
            raise ValueError("End time must be after start time")
        self.crew_ids = _unique(self.crew_ids)
        self.staff_ids = _unique(self.staff_ids)
        return self


class OrderCreate(BaseModel):
    client_id: uuid.UUID
    title: Title
    package_name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] | None = None
    couple_phone: Phone | None = Field(
        default=None, description="The couple's WhatsApp number for their album link (if not the client's)"
    )
    couple_phone_2: Phone | None = Field(default=None, description="The other partner's WhatsApp number")
    package_id: uuid.UUID | None = Field(default=None, description="A premade package (Settings, Packages)")
    total_amount_paise: Paise
    advance_paise: Annotated[int, Field(ge=0, le=100_000_000_00)] = Field(
        default=0, description="Recorded as the booking's first payment"
    )
    advance_method: PaymentMethod = PaymentMethod.CASH
    status: OrderStatus = Field(
        default=OrderStatus.CONFIRMED,
        description="confirmed (booked) or quoted (a query: the family is considering a quotation)",
    )
    notes: Notes | None = None
    contacts: Annotated[list[ContactIn], Field(max_length=2)] = Field(default_factory=list)
    functions: Annotated[list[FunctionIn], Field(min_length=1, max_length=20)]
    acknowledge_clashes: bool = False

    @model_validator(mode="after")
    def _check(self) -> OrderCreate:
        if self.advance_paise > self.total_amount_paise:
            raise ValueError("Advance can't be more than the total amount")
        if self.status not in (OrderStatus.CONFIRMED, OrderStatus.QUOTED):
            raise ValueError("A new booking is either booked or a query")
        return self


class OrderUpdate(BaseModel):
    client_id: uuid.UUID | None = None
    title: Title | None = None
    package_name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] | None = None
    couple_phone: Phone | None = None
    couple_phone_2: Phone | None = None
    package_id: uuid.UUID | None = None
    total_amount_paise: Paise | None = None
    notes: Notes | None = None
    status: OrderStatus | None = None


class FunctionCreate(FunctionIn):
    acknowledge_clashes: bool = False


class FunctionUpdate(BaseModel):
    name: FunctionName | None = None
    event_date: date | None = Field(default=None, description="Send null to make the date to be decided")
    date_tentative: bool | None = None
    start_time: time | None = None
    end_time: time | None = None
    venue: Venue | None = None
    notes: Notes | None = None
    crew_ids: IdList | None = None
    staff_ids: IdList | None = None
    acknowledge_clashes: bool = False


class ContactsReplace(BaseModel):
    contacts: Annotated[list[ContactIn], Field(max_length=2)]


class AvailabilityItem(BaseModel):
    function_id: uuid.UUID | None = None
    name: FunctionName | None = None
    event_date: date | None = None
    date_tentative: bool = False
    crew_ids: IdList = Field(default_factory=list)
    staff_ids: IdList = Field(default_factory=list)


class AvailabilityCheck(BaseModel):
    exclude_order_id: uuid.UUID | None = None
    functions: Annotated[list[AvailabilityItem], Field(min_length=1, max_length=20)]


ClashType = Literal["date", "crew", "staff"]


class Clash(BaseModel):
    type: ClashType
    event_date: date
    function_name: str | None
    other_order_id: uuid.UUID
    other_order_title: str
    other_function_name: str
    crew_member_id: uuid.UUID | None = None
    crew_member_name: str | None = None
    staff_membership_id: uuid.UUID | None = None
    staff_name: str | None = None
    # The other booking is still a query: shown for information, never blocks.
    tentative: bool = False


class AvailabilityOut(BaseModel):
    clashes: list[Clash]


class ClientRef(BaseModel):
    id: uuid.UUID
    full_name: str
    phone: str | None
    email: str | None


class CrewRef(BaseModel):
    id: uuid.UUID
    name: str
    role: str
    phone: str | None


class StaffRef(BaseModel):
    membership_id: uuid.UUID
    full_name: str | None
    role: Role


class ContactOut(BaseModel):
    id: uuid.UUID
    name: str
    phone: str
    relation: str | None


class FunctionOut(BaseModel):
    id: uuid.UUID
    name: str
    event_date: date | None
    date_tentative: bool
    start_time: time | None
    end_time: time | None
    venue: str | None
    notes: str | None
    crew: list[CrewRef]
    staff: list[StaffRef]


class OrderOut(BaseModel):
    id: uuid.UUID
    title: str
    client: ClientRef
    package_name: str | None
    couple_phone: str | None = Field(default=None, description="Null when the caller can't see contacts")
    couple_phone_2: str | None = Field(default=None, description="Null when the caller can't see contacts")
    package_id: uuid.UUID | None = None
    total_amount_paise: int | None = Field(description="Null when the caller can't see finances")
    paid_paise: int | None = Field(description="Sum of payments recorded for this booking")
    balance_paise: int | None
    status: OrderStatus
    notes: str | None
    contacts: list[ContactOut]
    functions: list[FunctionOut]
    created_at: datetime
    warnings: list[Clash] = Field(default_factory=list, description="Clashes the user acknowledged")


class OrderSummary(BaseModel):
    id: uuid.UUID
    title: str
    client_id: uuid.UUID
    client_name: str
    status: OrderStatus
    first_date: date | None
    last_date: date | None
    function_count: int
    total_amount_paise: int | None


class CalendarEntry(BaseModel):
    function_id: uuid.UUID
    order_id: uuid.UUID
    order_title: str
    client_name: str
    function_name: str
    event_date: date
    start_time: time | None
    end_time: time | None
    venue: str | None
    crew: list[str]
    staff: list[str]
    tentative: bool  # the booking is still a query, or this function's date is pencilled in


class ConfirmIn(BaseModel):
    """Marks a query as booked: dates and crew are checked again, the advance can be recorded,
    and the quotation the family agreed to is fixed."""

    acknowledge_clashes: bool = False
    advance_paise: Annotated[int, Field(ge=0, le=100_000_000_00)] = 0
    advance_method: PaymentMethod = PaymentMethod.CASH
