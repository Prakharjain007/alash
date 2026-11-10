import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, EmailStr, Field, StringConstraints, field_validator, model_validator

from app.features.auth.schemas import Phone
from app.features.billing import gst
from app.features.billing.models import (
    ExpenseCategory,
    InvoiceStatus,
    PaymentMethod,
    ShareDocument,
    TaxMode,
)

Paise = Annotated[int, Field(gt=0, le=100_000_000_00)]
Text120 = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)]
Text300 = Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)]
Text500 = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]
StateCode = Annotated[str, StringConstraints(pattern=r"^\d{2}$")]
Prefix = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9/\-_.]{0,20}$")]


def _check_state(code: str | None) -> str | None:
    if code is not None and code not in gst.STATES:
        raise ValueError("Choose a valid state")
    return code


class StateOut(BaseModel):
    code: str
    name: str


# --- business profiles --------------------------------------------------------------------


class ProfileIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=160)]
    gstin: Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True)] | None = None
    state_code: StateCode | None = None
    address: Annotated[str, StringConstraints(strip_whitespace=True, max_length=400)] | None = None
    phone: Phone | None = None
    email: EmailStr | None = None
    bank_details: Annotated[str, StringConstraints(strip_whitespace=True, max_length=400)] | None = None
    invoice_prefix: Prefix = "INV-"
    next_invoice_number: Annotated[int, Field(ge=1, le=9_999_999)] = 1
    receipt_prefix: Prefix = "RCPT-"
    next_receipt_number: Annotated[int, Field(ge=1, le=9_999_999)] = 1
    is_default: bool = False

    @model_validator(mode="after")
    def _check(self) -> ProfileIn:
        _check_state(self.state_code)
        if self.gstin:
            if not self.state_code:
                raise ValueError("Choose the state this GSTIN is registered in")
            if not gst.valid_gstin(self.gstin, self.state_code):
                raise ValueError("Enter a valid 15-character GSTIN for the chosen state")
        return self


class ProfileOut(BaseModel):
    id: uuid.UUID
    name: str
    gstin: str | None
    state_code: str | None
    address: str | None
    phone: str | None
    email: str | None
    bank_details: str | None
    invoice_prefix: str
    next_invoice_number: int
    receipt_prefix: str
    next_receipt_number: int
    is_default: bool


# --- lock -----------------------------------------------------------------------------------


Passcode = Annotated[str, StringConstraints(pattern=r"^\d{4,8}$")]


class PasscodeSet(BaseModel):
    passcode: Passcode | None = Field(description="Null removes the passcode")
    current_passcode: Passcode | None = None


class PasscodeUnlock(BaseModel):
    passcode: Passcode


class LockStatus(BaseModel):
    passcode_set: bool
    unlocked_until: datetime | None


# --- invoices -------------------------------------------------------------------------------


class LineIn(BaseModel):
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
    sac_code: Annotated[str, StringConstraints(pattern=r"^\d{4,8}$")] | None = None
    quantity: Annotated[int, Field(ge=1, le=10_000)] = 1
    unit_price_paise: Annotated[int, Field(ge=0, le=100_000_000_00)]
    gst_rate: Literal[0, 5, 12, 18, 28] = 18


class InvoiceIn(BaseModel):
    business_profile_id: uuid.UUID | None = None
    client_id: uuid.UUID
    order_id: uuid.UUID | None = None
    quotation_id: uuid.UUID | None = None
    issue_date: date
    due_date: date | None = None
    place_of_supply: StateCode | None = Field(default=None, description="Defaults to the letterhead's state")
    tax_mode: TaxMode = TaxMode.EXCLUSIVE
    notes: Text500 | None = None
    lines: Annotated[list[LineIn], Field(min_length=1, max_length=50)]
    apply_payment_ids: Annotated[list[uuid.UUID], Field(max_length=50)] = Field(
        default_factory=list,
        description="On create: payments already received (not yet on an invoice) that count towards it",
    )

    @model_validator(mode="after")
    def _check(self) -> InvoiceIn:
        _check_state(self.place_of_supply)
        if self.due_date and self.due_date < self.issue_date:
            raise ValueError("Due date can't be before the issue date")
        return self


class LineOut(BaseModel):
    id: uuid.UUID
    description: str
    sac_code: str | None
    quantity: int
    unit_price_paise: int
    gst_rate: int
    taxable_paise: int
    tax_paise: int


PaymentState = Literal["unpaid", "partial", "paid", "cancelled"]


class InvoiceSummary(BaseModel):
    id: uuid.UUID
    number: str
    issue_date: date
    due_date: date | None
    client_id: uuid.UUID
    client_name: str
    order_id: uuid.UUID | None
    total_paise: int
    paid_paise: int
    status: InvoiceStatus
    payment_state: PaymentState


class InvoiceOut(InvoiceSummary):
    business_profile: ProfileOut
    quotation_id: uuid.UUID | None
    place_of_supply: str
    tax_mode: TaxMode
    notes: str | None
    subtotal_paise: int
    cgst_paise: int
    sgst_paise: int
    igst_paise: int
    version: int
    lines: list[LineOut]
    created_at: datetime


class RevisionOut(BaseModel):
    version: int
    created_at: datetime
    total_paise: int
    snapshot: dict[str, object]


# --- payments -------------------------------------------------------------------------------


class PaymentIn(BaseModel):
    client_id: uuid.UUID | None = Field(
        default=None, description="Required unless an invoice or booking is given"
    )
    order_id: uuid.UUID | None = None
    invoice_id: uuid.UUID | None = None
    business_profile_id: uuid.UUID | None = None
    amount_paise: Paise
    method: PaymentMethod
    paid_on: date
    reference: Text120 | None = None
    notes: Text500 | None = None


class PaymentLinkIn(BaseModel):
    invoice_id: uuid.UUID | None = Field(description="Invoice this payment counts towards; null to unlink")


class PaymentOut(BaseModel):
    id: uuid.UUID
    receipt_number: str
    client_id: uuid.UUID
    client_name: str
    order_id: uuid.UUID | None
    invoice_id: uuid.UUID | None
    invoice_number: str | None
    amount_paise: int
    method: PaymentMethod
    paid_on: date
    reference: str | None
    notes: str | None
    voided: bool
    created_at: datetime


# --- expenses -------------------------------------------------------------------------------


class ExpenseIn(BaseModel):
    order_id: uuid.UUID | None = None
    category: ExpenseCategory
    amount_paise: Paise
    spent_on: date
    paid_to: Text120 | None = None
    crew_member_id: uuid.UUID | None = None
    membership_id: uuid.UUID | None = None
    method: PaymentMethod = PaymentMethod.CASH
    notes: Text500 | None = None

    @model_validator(mode="after")
    def _check(self) -> ExpenseIn:
        if self.crew_member_id and self.membership_id:
            raise ValueError("Pay either a crew member or a team member, not both")
        return self


class ExpenseOut(BaseModel):
    id: uuid.UUID
    order_id: uuid.UUID | None
    order_title: str | None
    category: ExpenseCategory
    amount_paise: int
    spent_on: date
    paid_to: str | None
    crew_member_id: uuid.UUID | None
    membership_id: uuid.UUID | None
    payee_name: str | None
    method: PaymentMethod
    notes: str | None
    created_at: datetime


# --- quotations ----------------------------------------------------------------------------


class QuotationUploadIn(BaseModel):
    size_bytes: Annotated[int, Field(gt=0, le=10_485_760)]


class UploadTicket(BaseModel):
    key: str
    upload_url: str
    method: str
    headers: dict[str, str]
    expires_in: int


class QuotationIn(BaseModel):
    client_id: uuid.UUID
    order_id: uuid.UUID | None = None
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=160)]
    amount_paise: Paise | None = None
    key: Annotated[str, StringConstraints(max_length=300)]
    note: Text300 | None = None


class QuotationVersionIn(BaseModel):
    key: Annotated[str, StringConstraints(max_length=300)]
    note: Text300 | None = None
    amount_paise: Paise | None = None


class QuotationVersionOut(BaseModel):
    version: int
    file_size: int
    note: str | None
    created_at: datetime
    download_url: str


class QuotationOut(BaseModel):
    id: uuid.UUID
    title: str
    client_id: uuid.UUID
    client_name: str
    order_id: uuid.UUID | None
    amount_paise: int | None
    current_version: int
    versions: list[QuotationVersionOut]
    invoice_ids: list[uuid.UUID]
    created_at: datetime
    updated_at: datetime


# --- share links ---------------------------------------------------------------------------


class ShareIn(BaseModel):
    document_type: ShareDocument
    document_id: uuid.UUID


class ShareOut(BaseModel):
    id: uuid.UUID
    document_type: ShareDocument
    document_id: uuid.UUID
    url: str
    created_at: datetime
    expires_at: datetime
    open_count: int
    last_opened_at: datetime | None


# --- ledger and summary --------------------------------------------------------------------


class LedgerEntry(BaseModel):
    date: date
    kind: Literal["invoice", "payment"]
    reference: str
    description: str
    debit_paise: int
    credit_paise: int
    balance_paise: int
    document_id: uuid.UUID


class LedgerOut(BaseModel):
    client_id: uuid.UUID
    client_name: str
    invoiced_paise: int
    received_paise: int
    balance_paise: int
    entries: list[LedgerEntry]


class MonthTrend(BaseModel):
    month: str = Field(description="Calendar month, YYYY-MM")
    invoiced_paise: int
    received_paise: int
    expenses_paise: int


class SummaryOut(BaseModel):
    start: date
    end: date
    invoiced_paise: int
    received_paise: int
    expenses_paise: int
    outstanding_paise: int = Field(description="All issued invoices minus payments against them")


class ExpenseFilter(BaseModel):
    order_id: uuid.UUID | None = None
    category: ExpenseCategory | None = None

    @field_validator("category")
    @classmethod
    def _noop(cls, v: ExpenseCategory | None) -> ExpenseCategory | None:
        return v
