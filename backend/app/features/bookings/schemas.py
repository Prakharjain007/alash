import re
import uuid
from datetime import date, datetime, time
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import AfterValidator, BaseModel, Field, StringConstraints, model_validator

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
PersonName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Brief = Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)]


def _check_map_url(value: str) -> str:
    parts = urlsplit(value)
    if parts.scheme not in ("http", "https") or not parts.netloc or re.search(r"\s", value):
        raise ValueError("Enter a map link that starts with http:// or https://")
    return value


MapUrl = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=500),
    AfterValidator(_check_map_url),
]


def suggested_title(bride: str | None, groom: str | None) -> str | None:
    """'Priya & Arjun wedding' from the couple's first names, for a booking left without a title."""
    names = [n.split()[0] for n in (bride, groom) if n and n.strip()]
    return f"{' & '.join(names)} wedding" if names else None


def _unique(ids: list[uuid.UUID]) -> list[uuid.UUID]:
    return list(dict.fromkeys(ids))


class ContactIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    phone: Phone
    relation: Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)] | None = None


class CrewAssignmentIn(BaseModel):
    """Fee and brief for one crew member on one function. Leave `fee_paise` out to use their
    daily rate; send null for no fee."""

    crew_member_id: uuid.UUID
    fee_paise: Paise | None = None
    brief: Brief | None = None


AssignmentList = Annotated[list[CrewAssignmentIn], Field(max_length=30)]


class FunctionIn(BaseModel):
    name: FunctionName
    event_date: date | None = Field(default=None, description="Leave empty while the date is to be decided")
    date_tentative: bool = Field(default=False, description="The date is pencilled in, not fixed")
    start_time: time | None = None
    end_time: time | None = None
    venue: Venue | None = None
    map_url: MapUrl | None = Field(default=None, description="A maps link to the venue (http or https)")
    notes: Notes | None = None
    crew_ids: IdList = Field(default_factory=list)
    crew_details: AssignmentList = Field(
        default_factory=list,
        description="Fee and brief per crew member; members listed here are assigned too",
    )
    staff_ids: IdList = Field(default_factory=list, description="Membership IDs of studio team members")

    @model_validator(mode="after")
    def _check(self) -> FunctionIn:
        if self.start_time and self.end_time and self.end_time <= self.start_time:
            raise ValueError("End time must be after start time")
        self.crew_ids = _unique([*self.crew_ids, *(d.crew_member_id for d in self.crew_details)])
        self.staff_ids = _unique(self.staff_ids)
        return self


class OrderCreate(BaseModel):
    client_id: uuid.UUID
    title: Title | None = Field(
        default=None, description="Leave empty to use the couple's names ('Priya & Arjun wedding')"
    )
    bride_name: PersonName | None = None
    groom_name: PersonName | None = None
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
        if not self.title:
            self.title = suggested_title(self.bride_name, self.groom_name)
            if not self.title:
                raise ValueError("Enter a title, or the bride's and groom's names")
        return self


class OrderUpdate(BaseModel):
    client_id: uuid.UUID | None = None
    title: Title | None = None
    bride_name: PersonName | None = None
    groom_name: PersonName | None = None
    package_name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] | None = None
    couple_phone: Phone | None = None
    couple_phone_2: Phone | None = None
    package_id: uuid.UUID | None = None
    total_amount_paise: Paise | None = None
    notes: Notes | None = None
    status: OrderStatus | None = None
    dispatch_on: date | None = Field(default=None, description="When albums, prints or drives leave")
    deliver_by: date | None = Field(default=None, description="When they should reach the client")
    dispatch_note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = None


class FunctionCreate(FunctionIn):
    acknowledge_clashes: bool = False


class FunctionUpdate(BaseModel):
    name: FunctionName | None = None
    event_date: date | None = Field(default=None, description="Send null to make the date to be decided")
    date_tentative: bool | None = None
    start_time: time | None = None
    end_time: time | None = None
    venue: Venue | None = None
    map_url: MapUrl | None = None
    notes: Notes | None = None
    crew_ids: IdList | None = None
    crew_details: AssignmentList | None = Field(
        default=None, description="Fee and brief per crew member; members listed here are assigned too"
    )
    staff_ids: IdList | None = None
    acknowledge_clashes: bool = False


class CrewAssignmentUpdate(BaseModel):
    """Change one crew member's fee or brief on a function. Fields left out stay as they are."""

    fee_paise: Paise | None = None
    brief: Brief | None = None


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


class DayWarning(BaseModel):
    """A date the studio closed, or already full against its functions-per-day limit. Warns only."""

    event_date: date
    kind: Literal["closed", "full"]
    limit: int
    booked: int = Field(description="Booked functions already on that date, not counting this booking")
    note: str | None = None


class AvailabilityOut(BaseModel):
    clashes: list[Clash]
    days: list[DayWarning] = Field(default_factory=list)


class ClientRef(BaseModel):
    id: uuid.UUID
    full_name: str
    phone: str | None
    email: str | None
    city: str | None = Field(default=None, description="Null when the caller can't see contacts")
    address: str | None = Field(default=None, description="Null when the caller can't see contacts")


class CrewRef(BaseModel):
    id: uuid.UUID
    name: str
    role: str
    phone: str | None
    fee_paise: int | None = Field(default=None, description="Null when the caller can't see finances")
    brief: str | None = None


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
    map_url: str | None = None
    notes: str | None
    crew: list[CrewRef]
    staff: list[StaffRef]


class MissingDetail(BaseModel):
    """A gap worth filling in. Shown after a save; never blocks."""

    key: Literal["no_date", "no_venue", "no_crew", "no_contact"]
    message: str
    function_ids: list[uuid.UUID] = Field(default_factory=list)


class OrderOut(BaseModel):
    id: uuid.UUID
    number: str
    title: str
    bride_name: str | None = None
    groom_name: str | None = None
    client: ClientRef
    package_name: str | None
    couple_phone: str | None = Field(default=None, description="Null when the caller can't see contacts")
    couple_phone_2: str | None = Field(default=None, description="Null when the caller can't see contacts")
    package_id: uuid.UUID | None = None
    total_amount_paise: int | None = Field(description="Null when the caller can't see finances")
    paid_paise: int | None = Field(description="Sum of payments recorded for this booking")
    balance_paise: int | None
    overdue_paise: int | None = Field(
        default=None,
        description="Unpaid on issued invoices past their due date, at most the balance. "
        "Null when the caller can't see finances",
    )
    overdue_since: date | None = Field(
        default=None, description="Earliest due date among the overdue invoices"
    )
    status: OrderStatus
    notes: str | None
    dispatch_on: date | None = None
    deliver_by: date | None = None
    dispatch_note: str | None = None
    contacts: list[ContactOut]
    functions: list[FunctionOut]
    created_at: datetime
    warnings: list[Clash] = Field(default_factory=list, description="Clashes the user acknowledged")
    missing: list[MissingDetail] = Field(
        default_factory=list, description="Details still to fill in (open bookings only)"
    )


class OrderSummary(BaseModel):
    id: uuid.UUID
    number: str
    title: str
    client_id: uuid.UUID
    client_name: str
    status: OrderStatus
    first_date: date | None
    last_date: date | None
    function_count: int
    total_amount_paise: int | None


class BookingTotals(BaseModel):
    """Totals for the bookings that match the list's filters. Money is null without finance access."""

    count: int
    total_amount_paise: int | None
    received_paise: int | None
    balance_paise: int | None


Prefix = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=12, pattern=r"^[A-Za-z0-9/_#-]*$")
]


class NumberingOut(BaseModel):
    prefix: str
    next_number: int
    preview: str = Field(description="What the next booking's number will look like")


class NumberingIn(BaseModel):
    prefix: Prefix | None = Field(default=None, description="Letters, digits and - / _ # (empty for none)")
    next_number: Annotated[int, Field(ge=1, le=99_999_999)] | None = None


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
    crew_ids: list[uuid.UUID] = Field(default_factory=list, description="Same order as `crew`")
    staff: list[str]
    tentative: bool  # the booking is still a query, or this function's date is pencilled in


class ConfirmIn(BaseModel):
    """Marks a query as booked: dates and crew are checked again, the advance can be recorded,
    and the quotation the family agreed to is fixed."""

    acknowledge_clashes: bool = False
    advance_paise: Annotated[int, Field(ge=0, le=100_000_000_00)] = 0
    advance_method: PaymentMethod = PaymentMethod.CASH


class NextStep(BaseModel):
    """What the studio should do next for one open booking (Today view)."""

    order_id: uuid.UUID
    title: str
    client_name: str
    key: Literal[
        "send_quotation",
        "follow_up",
        "mark_booked",
        "record_advance",
        "upload",
        "share_gallery",
        "selection",
        "export",
        "collect",
    ]
    label: str
    tab: Literal["functions", "quotation", "photos", "gallery", "money"] = Field(
        description="The booking tab where the step is done"
    )
    late: bool
    since: date | None = Field(default=None, description="When the step became due")
    first_date: date | None = Field(default=None, description="The booking's first function")


class EditorsIn(BaseModel):
    membership_ids: Annotated[list[uuid.UUID], Field(max_length=20)] = Field(default_factory=list)


class EditorsOut(BaseModel):
    membership_ids: list[uuid.UUID]
