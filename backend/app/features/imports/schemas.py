from typing import Literal

from pydantic import BaseModel, Field

ImportMode = Literal["clients", "bookings"]
RowAction = Literal["create", "skip", "error"]


class ImportFieldOut(BaseModel):
    key: str
    label: str
    group: str = Field(description="Client, Booking, Function, Family contacts or Payment")
    hint: str | None = None
    modes: list[ImportMode] = Field(description="Which imports use this field")


class ImportInspectOut(BaseModel):
    headers: list[str]
    sample: list[list[str]] = Field(description="The first few data rows, as text")
    row_count: int = Field(description="Data rows with something in them")
    suggested: dict[str, int | None] = Field(
        description="Field key to the column (0-based) its header looks like; null when none matched"
    )
    fields: list[ImportFieldOut]
    max_rows: int
    max_bytes: int


class ImportRowOut(BaseModel):
    row: int = Field(description="Spreadsheet row number (the header is row 1)")
    action: RowAction
    message: str
    warnings: list[str] = Field(default_factory=list)


class ImportBookingOut(BaseModel):
    id: str
    number: str
    title: str


class ImportReport(BaseModel):
    """The same shape for the preview (nothing saved) and the import (saved)."""

    mode: ImportMode
    done: bool = Field(description="False for a preview, true once the rows were saved")
    clients_new: int
    clients_existing: int = Field(description="Bookings attached to a client already on file")
    clients_skipped: int = Field(description="Clients skipped: that mobile is already on file")
    bookings_new: int
    bookings_skipped: int = Field(description="Skipped: the client already has that booking")
    functions: int
    payments: int
    payments_paise: int
    rows_with_problems: int
    rows: list[ImportRowOut] = Field(description="At most 300 rows, problems first")
    rows_truncated: bool
    bookings: list[ImportBookingOut] = Field(
        default_factory=list, description="Bookings created (after the import), for the Drive step"
    )
