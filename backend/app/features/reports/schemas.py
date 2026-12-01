import uuid
from datetime import date
from typing import Literal

from pydantic import BaseModel

ReportName = Literal["monthly", "dues", "crew", "bookings"]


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
