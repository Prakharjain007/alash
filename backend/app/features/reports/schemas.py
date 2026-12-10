import uuid
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

ReportName = Literal["monthly", "dues", "crew", "bookings", "receivables", "pnl"]


class MonthRow(BaseModel):
    month: str  # "2026-12"
    bookings: int
    booked_paise: int
    invoiced_paise: int
    received_paise: int
    expenses_paise: int
    net_paise: int  # received minus spent


class MonthlyReport(BaseModel):
    start: date
    end: date
    rows: list[MonthRow]


class DueRow(BaseModel):
    client_id: uuid.UUID
    client_name: str
    phone: str | None
    charged_paise: int
    received_paise: int
    balance_paise: int
    last_payment_on: date | None


class DuesReport(BaseModel):
    rows: list[DueRow]
    total_paise: int


class CrewRow(BaseModel):
    crew_member_id: uuid.UUID
    name: str
    role: str
    functions: int
    earned_paise: int
    paid_paise: int
    owed_paise: int


class CrewReport(BaseModel):
    start: date
    end: date
    rows: list[CrewRow]


class BookingRow(BaseModel):
    order_id: uuid.UUID
    title: str
    client_name: str
    status: str
    first_date: date | None
    total_paise: int
    received_paise: int
    balance_paise: int


class BookingsReport(BaseModel):
    start: date
    end: date
    rows: list[BookingRow]


# --- receivables (B9) -------------------------------------------------------------------------

DueBasis = Literal["plan", "invoice", "booking"]


class Ageing(BaseModel):
    """Money still owed, by how long it has been overdue."""

    not_due_paise: int = Field(0, description="Not yet due, or no due date")
    d0_30_paise: int = Field(0, description="Up to 30 days overdue")
    d31_60_paise: int = 0
    d61_90_paise: int = 0
    d90_plus_paise: int = Field(0, description="More than 90 days overdue")
    total_paise: int = 0


class ReceivableRow(Ageing):
    order_id: uuid.UUID | None
    invoice_id: uuid.UUID | None = Field(None, description="Set for an invoice that isn't on a booking")
    title: str
    client_id: uuid.UUID
    client_name: str
    phone: str | None
    basis: DueBasis = Field(
        description="Due dates come from the payment plan, the invoices, or the first function date"
    )
    charged_paise: int
    received_paise: int
    oldest_due_on: date | None = Field(None, description="Earliest overdue date still unpaid")
    days_overdue: int = 0


class DueSoon(BaseModel):
    order_id: uuid.UUID | None
    invoice_id: uuid.UUID | None
    title: str
    client_id: uuid.UUID
    client_name: str
    phone: str | None
    label: str = Field(description="The instalment label, the invoice number, or Balance")
    due_on: date
    amount_paise: int = Field(description="Still to pay on this instalment")
    charged_paise: int
    received_paise: int
    balance_paise: int = Field(description="Everything still owed on the booking")


class ReceivablesReport(BaseModel):
    as_of: date
    rows: list[ReceivableRow]
    totals: Ageing
    due_this_week: list[DueSoon] = Field(description="Instalments due today and in the next 6 days")
    due_this_week_paise: int


# --- year view (R5) ---------------------------------------------------------------------------


class YearMonth(BaseModel):
    label: str = Field(description='Month name, "Apr"')
    this_month: str = Field(description='"2026-04"')
    last_month: str = Field(description='"2025-04"')
    bookings: int
    booked_paise: int
    received_paise: int
    last_bookings: int
    last_booked_paise: int
    last_received_paise: int


class YearTotals(BaseModel):
    bookings: int
    booked_paise: int
    received_paise: int
    average_paise: int = Field(description="Booked value divided by bookings")


class SourceRow(BaseModel):
    source: str = Field(description="Where the client came from, as recorded on the client")
    bookings: int
    booked_paise: int
    last_bookings: int
    last_booked_paise: int


class YearReport(BaseModel):
    kind: Literal["financial", "calendar"] = Field(
        description="Indian studios use the financial year (April to March); others the calendar year"
    )
    label: str = Field(description='"FY 2026-27" or "2026"')
    last_label: str
    start: date
    end: date
    months: list[YearMonth]
    this: YearTotals
    last: YearTotals
    sources: list[SourceRow]


# --- studio P&L (R6) --------------------------------------------------------------------------


class PnlCategory(BaseModel):
    key: str = Field(description='A built-in category ("rent") or "custom:<id>"')
    label: str
    total_paise: int


class PnlMonth(BaseModel):
    month: str
    received_paise: int
    expenses_paise: int = Field(description="Recorded expenses")
    overheads_paise: int = Field(description="Fixed monthly overheads")
    spent_paise: int
    net_paise: int = Field(description="Received minus spent")
    by_category: dict[str, int] = Field(description="Spent per category key, expenses and overheads together")


class PnlReport(BaseModel):
    start: date
    end: date
    months: list[PnlMonth]
    categories: list[PnlCategory]
    received_paise: int
    spent_paise: int
    net_paise: int
    monthly_overhead_paise: int = Field(description="Overheads counted in the current month")
