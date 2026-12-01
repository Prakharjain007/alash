import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from app.features.auth.schemas import Phone

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
City = Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)]
Address = Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)]
Notes = Annotated[str, StringConstraints(strip_whitespace=True, max_length=5000)]
Source = Annotated[str, StringConstraints(strip_whitespace=True, max_length=40)]
Company = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)]
# Checked as an Indian GSTIN in the service when the studio is in India; a plain tax ID elsewhere.
TaxId = Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, max_length=20)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]

# Suggested in the client form; the studio may type its own.
SOURCE_PRESETS = ("Instagram", "Referral", "Walk-in", "Website", "Google", "Other")

# Computed from the client's bookings (never a pipeline): lead = no booking yet; booked = a query or
# booking with a function today or later (or no date yet); past = every booked function is over.
# "lost" is the one status the studio sets by hand.
ClientStatus = Literal["lead", "booked", "past", "lost"]

Relation = Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)]


class ClientContact(BaseModel):
    """Another family member the studio deals with, e.g. the bride's father."""

    name: Name
    phone: Phone | None = None
    relation: Relation | None = None


Contacts = Annotated[list[ClientContact], Field(max_length=4)]


class ClientCreate(BaseModel):
    full_name: Name
    phone: Phone | None = None
    email: EmailStr | None = None
    city: City | None = None
    address: Address | None = None
    notes: Notes | None = None
    source: Source | None = Field(default=None, description="Instagram, Referral, Walk-in... or free text")
    company: Company | None = None
    gstin: TaxId | None = Field(default=None, description="GSTIN (India) for invoices to a business")
    contacts: Contacts = Field(default_factory=list, description="Up to 4 other family contacts")


class ClientUpdate(BaseModel):
    full_name: Name | None = None
    phone: Phone | None = None
    email: EmailStr | None = None
    city: City | None = None
    address: Address | None = None
    notes: Notes | None = None
    source: Source | None = None
    company: Company | None = None
    gstin: TaxId | None = None
    contacts: Contacts | None = None


class LostIn(BaseModel):
    reason: Reason | None = Field(default=None, description="Why they went elsewhere (optional)")


class ClientOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    full_name: str
    phone: str | None
    email: str | None
    city: str | None
    address: str | None
    notes: str | None
    source: str | None = None
    company: str | None = None
    gstin: str | None = None
    contacts: list[ClientContact] = Field(default_factory=list)
    status: ClientStatus = "lead"
    lost_at: datetime | None = None
    lost_reason: str | None = None
    created_at: datetime
    # Bookings by stage (filled in on the client list): booked = confirmed or completed.
    booked: int = 0
    queries: int = 0
    closed: int = 0


class ClientSummary(BaseModel):
    total: int
    booked: int = Field(description="With a booked (or completed) booking")
    queries: int = Field(description="With a query not yet booked")
    no_bookings: int


class ImportProblem(BaseModel):
    row: int = Field(description="Spreadsheet row number (the header is row 1)")
    message: str


class ClientImportOut(BaseModel):
    added: int
    duplicates: int = Field(description="Skipped: a client with that mobile is already on file")
    problems: list[ImportProblem] = Field(description="Rows that were skipped, at most 50 listed")
