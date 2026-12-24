"""A guided spreadsheet import: clients, or bookings with their functions, family contacts and payments.

Works on a file the studio saved from Excel or Google Sheets (.xlsx or .csv). It is stateless: the file is
sent again for each step (inspect, preview, import), so nothing is stored between steps. Every row is
checked and reported by its spreadsheet row number. All rows that pass are saved in one transaction; a
booking with a problem row is skipped whole, never half-saved. Not tied to any other product's file layout.
"""

import csv
import io
import re
import uuid
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any
from zoneinfo import ZoneInfo

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font
from pydantic import TypeAdapter, ValidationError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, UnprocessableError
from app.core.permissions import Capability
from app.features.audit import service as audit
from app.features.auth.schemas import Phone
from app.features.billing import service as billing
from app.features.billing.models import PaymentMethod
from app.features.billing.schemas import PaymentIn
from app.features.bookings import schemas as booking_schemas
from app.features.bookings import service as bookings
from app.features.bookings.models import CLOSED_STATUSES, EventFunction, Order, OrderStatus
from app.features.clients import schemas as client_schemas
from app.features.clients.models import Client
from app.features.clients.service import _check_tax_id
from app.features.imports import schemas
from app.features.studios.dependencies import StudioContext

IST = ZoneInfo("Asia/Kolkata")
MAX_BYTES = 2 * 1024 * 1024
MAX_CLIENT_ROWS = 2000
MAX_BOOKING_ROWS = 300  # each booking runs the same checks as saving one by hand, so fewer per request
MAX_REPORT_ROWS = 300
SAMPLE_ROWS = 5

_phone = TypeAdapter(Phone)


@dataclass(frozen=True)
class Field_:
    key: str
    label: str
    group: str
    modes: tuple[str, ...]
    names: tuple[str, ...]  # normalised header spellings that match this field
    hint: str | None = None


_B = ("bookings",)
_CB = ("clients", "bookings")

FIELDS: tuple[Field_, ...] = (
    Field_(
        "full_name",
        "Client name",
        "Client",
        _CB,
        ("name", "fullname", "clientname", "customername", "customer", "client", "familyname"),
    ),
    Field_(
        "phone",
        "Client mobile",
        "Client",
        _CB,
        (
            "mobile",
            "phone",
            "mobilenumber",
            "phonenumber",
            "whatsapp",
            "contactnumber",
            "clientmobile",
            "clientphone",
        ),
        "Used to spot clients you already have",
    ),
    Field_("email", "Email", "Client", _CB, ("email", "emailid", "emailaddress")),
    Field_("city", "City", "Client", _CB, ("city", "town")),
    Field_("source", "Source", "Client", _CB, ("source", "leadsource", "howfound")),
    Field_("company", "Company", "Client", ("clients",), ("company", "firm", "organisation", "organization")),
    Field_("gstin", "GSTIN", "Client", ("clients",), ("gstin", "gst", "gstno", "gstnumber")),
    Field_(
        "client_notes",
        "Client notes",
        "Client",
        ("clients",),
        ("notes", "remarks", "comments", "clientnotes"),
    ),
    Field_(
        "booking_ref",
        "Booking reference",
        "Booking",
        _B,
        ("bookingref", "ref", "orderid", "orderno", "bookingid", "bookingno", "bookingnumber", "eventid"),
        "Rows with the same reference become one booking with several functions",
    ),
    Field_(
        "title", "Booking title", "Booking", _B, ("title", "bookingtitle", "event", "eventname", "ordername")
    ),
    Field_("bride_name", "Bride", "Booking", _B, ("bride", "bridename")),
    Field_("groom_name", "Groom", "Booking", _B, ("groom", "groomname")),
    Field_("package_name", "Package", "Booking", _B, ("package", "packagename", "plan")),
    Field_(
        "total_amount",
        "Total amount (₹)",
        "Booking",
        _B,
        (
            "total",
            "totalamount",
            "amount",
            "packageamount",
            "packageprice",
            "price",
            "dealamount",
            "contractvalue",
            "quotationamount",
            "billamount",
        ),
    ),
    Field_(
        "status",
        "Status",
        "Booking",
        _B,
        ("status", "stage", "bookingstatus"),
        "Booked, or Query. Cancelled rows are skipped",
    ),
    Field_("booking_notes", "Booking notes", "Booking", _B, ("notes", "remarks", "comments", "bookingnotes")),
    Field_(
        "function_name",
        "Function",
        "Function",
        _B,
        ("function", "functionname", "ceremony", "eventtype", "program", "programme"),
    ),
    Field_(
        "function_date",
        "Function date",
        "Function",
        _B,
        ("date", "eventdate", "functiondate", "weddingdate", "shootdate"),
        "Day first, like 12/02/2027",
    ),
    Field_("venue", "Venue", "Function", _B, ("venue", "location", "place")),
    Field_(
        "contact1_name",
        "Family contact 1",
        "Family contacts",
        _B,
        ("contact1", "contact1name", "poc", "pocname", "poc1", "poc1name", "familycontact"),
    ),
    Field_(
        "contact1_phone",
        "Contact 1 mobile",
        "Family contacts",
        _B,
        ("contact1phone", "contact1mobile", "pocphone", "pocmobile", "poc1phone", "poc1mobile"),
    ),
    Field_(
        "contact1_relation",
        "Contact 1 relation",
        "Family contacts",
        _B,
        ("contact1relation", "pocrelation", "poc1relation", "relation"),
    ),
    Field_(
        "contact2_name",
        "Family contact 2",
        "Family contacts",
        _B,
        ("contact2", "contact2name", "poc2", "poc2name"),
    ),
    Field_(
        "contact2_phone",
        "Contact 2 mobile",
        "Family contacts",
        _B,
        ("contact2phone", "contact2mobile", "poc2phone", "poc2mobile"),
    ),
    Field_(
        "contact2_relation", "Contact 2 relation", "Family contacts", _B, ("contact2relation", "poc2relation")
    ),
    Field_(
        "paid_amount",
        "Amount received (₹)",
        "Payment",
        _B,
        (
            "paid",
            "amountpaid",
            "received",
            "amountreceived",
            "advance",
            "advancepaid",
            "paymentreceived",
            "paidamount",
        ),
        "Each row with an amount becomes a payment record",
    ),
    Field_(
        "paid_on",
        "Received on",
        "Payment",
        _B,
        ("paiddate", "paidon", "paymentdate", "receiveddate", "receivedon", "advancedate"),
        "Left empty: today's date is used",
    ),
    Field_(
        "paid_method", "Paid by", "Payment", _B, ("paymentmethod", "method", "mode", "paymentmode", "paidby")
    ),
)
FIELD_BY_KEY = {f.key: f for f in FIELDS}

_DATE_FORMATS = (
    "%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%d/%m/%y", "%d-%m-%y", "%d %b %Y", "%d %B %Y",
    "%d-%b-%Y", "%d %b %y", "%b %d, %Y", "%B %d, %Y",
)  # fmt: skip
_METHODS = {
    "cash": PaymentMethod.CASH,
    "upi": PaymentMethod.UPI,
    "gpay": PaymentMethod.UPI,
    "phonepe": PaymentMethod.UPI,
    "paytm": PaymentMethod.UPI,
    "online": PaymentMethod.UPI,
    "bank": PaymentMethod.BANK_TRANSFER,
    "banktransfer": PaymentMethod.BANK_TRANSFER,
    "neft": PaymentMethod.BANK_TRANSFER,
    "imps": PaymentMethod.BANK_TRANSFER,
    "rtgs": PaymentMethod.BANK_TRANSFER,
    "card": PaymentMethod.CARD,
    "cheque": PaymentMethod.CHEQUE,
    "check": PaymentMethod.CHEQUE,
}
_BOOKED = {"booked", "confirmed", "confirm", "completed", "complete", "done", "delivered", "closed", "won"}
_QUERY = {"query", "quoted", "quote", "enquiry", "inquiry", "lead", "pending", "tentative", "awaiting", "new"}
_CANCELLED = {"cancelled", "canceled", "declined", "lost", "rejected"}


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def _cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, float) and value.is_integer():
        value = int(value)  # a mobile or amount typed as a number
    return str(value).strip()


@dataclass
class Table:
    headers: list[str]
    rows: list[tuple[int, list[str]]]  # (spreadsheet row number, cells), blank rows already dropped


def read_table(data: bytes, filename: str) -> Table:
    if len(data) > MAX_BYTES:
        raise UnprocessableError(
            "The file is over 2 MB. Split it into smaller files.", code="import_too_large"
        )
    is_xlsx = data[:2] == b"PK"  # an .xlsx is a zip file; anything else is read as text
    raw: list[list[str]]
    if is_xlsx:
        try:
            wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
            raw = [[_cell(c) for c in row] for row in wb.worksheets[0].iter_rows(values_only=True)]
            wb.close()
        except Exception as exc:
            raise _unreadable() from exc
    else:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("cp1252", errors="replace")
        if not text.strip() or "\x00" in text:
            raise _unreadable()
        first = text.splitlines()[0]
        delimiter = max((",", ";", "\t"), key=first.count)
        raw = [[c.strip() for c in row] for row in csv.reader(io.StringIO(text), delimiter=delimiter)]
    if not raw or not any(raw[0]):
        raise UnprocessableError("The first row needs column headings.", code="import_no_header")
    headers = raw[0]
    while headers and not headers[-1]:
        headers.pop()
    rows = [(n, r) for n, r in enumerate(raw[1:], start=2) if any(r)]
    return Table(headers=headers, rows=rows)


def _unreadable() -> UnprocessableError:
    return UnprocessableError(
        "That isn't an Excel or CSV file we can read. Save it as .xlsx or .csv and try again.",
        code="import_unreadable",
    )


def suggest_mapping(headers: list[str], mode: str) -> dict[str, int | None]:
    """Field key → the column whose heading looks like it. A column is given to one field only."""
    out: dict[str, int | None] = {}
    taken: set[int] = set()
    normalised = [_norm(h) for h in headers]
    for f in FIELDS:
        if mode not in f.modes:
            continue
        names = {*f.names, _norm(re.sub(r"\(.*?\)", "", f.label))}  # the sample file's own headings too
        match = next((i for i, h in enumerate(normalised) if h and h in names and i not in taken), None)
        out[f.key] = match
        if match is not None:
            taken.add(match)
    return out


def inspect(ctx: StudioContext, table: Table, mode: schemas.ImportMode) -> schemas.ImportInspectOut:
    _require(ctx, mode, set())
    return schemas.ImportInspectOut(
        headers=table.headers,
        sample=[
            r[: len(table.headers)] + [""] * (len(table.headers) - len(r))
            for _, r in table.rows[:SAMPLE_ROWS]
        ],
        row_count=len(table.rows),
        suggested=suggest_mapping(table.headers, mode),
        fields=[
            schemas.ImportFieldOut(key=f.key, label=f.label, group=f.group, hint=f.hint, modes=list(f.modes))
            for f in FIELDS
        ],
        max_rows=MAX_CLIENT_ROWS if mode == "clients" else MAX_BOOKING_ROWS,
        max_bytes=MAX_BYTES,
    )


def template_xlsx(mode: schemas.ImportMode) -> bytes:
    """A sample file whose headings the column matcher recognises, so every column maps by itself."""
    fields = [f for f in FIELDS if mode in f.modes]
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "Bookings" if mode == "bookings" else "Clients"
    ws.append(
        [
            f.label.replace(" (₹)", "")
            if f.key not in ("total_amount", "paid_amount")
            else f.label.split(" (")[0]
            for f in fields
        ]
    )
    for cell in ws[1]:
        cell.font = Font(bold=True)
    samples: list[dict[str, str]]
    if mode == "clients":
        samples = [
            {
                "full_name": "Priya Sharma",
                "phone": "9812345678",
                "email": "priya@example.com",
                "city": "Jaipur",
                "source": "Instagram",
                "client_notes": "Wedding in Feb",
            }
        ]
    else:
        who = {"full_name": "Priya Sharma", "phone": "9812345678", "booking_ref": "A1"}
        samples = [
            {
                **who,
                "city": "Jaipur",
                "bride_name": "Priya",
                "groom_name": "Arjun",
                "package_name": "Gold",
                "total_amount": "250000",
                "status": "Booked",
                "function_name": "Haldi",
                "function_date": "10/02/2027",
                "venue": "Sharma residence",
                "contact1_name": "Rahul Sharma",
                "contact1_phone": "9811111111",
                "contact1_relation": "Bride's brother",
                "paid_amount": "50000",
                "paid_on": "05/01/2027",
                "paid_method": "UPI",
            },
            {**who, "function_name": "Wedding", "function_date": "12/02/2027", "venue": "Taj Palace"},
        ]
    for s in samples:
        ws.append([s.get(f.key, "") for f in fields])
    for i in range(len(fields)):
        ws.column_dimensions[ws.cell(row=1, column=i + 1).column_letter].width = 20
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def _require(ctx: StudioContext, mode: str, mapped: set[str]) -> None:
    ctx.require(Capability.CLIENTS_WRITE)
    if mode == "bookings":
        ctx.require(Capability.BOOKINGS_WRITE)
        if mapped & {"paid_amount", "paid_on", "paid_method"}:
            ctx.require(Capability.BILLING_MANAGE)


def parse_mapping(raw: str, headers: list[str], mode: str) -> dict[str, int]:
    """The studio's choices as field → column, checked against this file's columns."""
    import json

    try:
        loaded = json.loads(raw)
        assert isinstance(loaded, dict)
    except (ValueError, AssertionError) as exc:
        raise UnprocessableError("The column choices could not be read.", code="import_bad_mapping") from exc
    mapping: dict[str, int] = {}
    seen: set[int] = set()
    for key, col in loaded.items():
        if col is None or col == "":
            continue
        field_ = FIELD_BY_KEY.get(key)
        if field_ is None or mode not in field_.modes:
            raise UnprocessableError(f"Unknown field: {key}.", code="import_bad_mapping")
        if not isinstance(col, int) or isinstance(col, bool) or not 0 <= col < len(headers):
            raise UnprocessableError("A chosen column is not in the file.", code="import_bad_mapping")
        if col in seen:
            raise UnprocessableError(
                f"The column “{headers[col] or col + 1}” is chosen for two fields.", code="import_bad_mapping"
            )
        seen.add(col)
        mapping[key] = col
    if mode == "clients" and "full_name" not in mapping:
        raise UnprocessableError(
            "Choose the column that holds the client's name.", code="import_mapping_incomplete"
        )
    if mode == "bookings" and not mapping.keys() & {"full_name", "phone"}:
        raise UnprocessableError(
            "Choose the column with the client's name or mobile, so each booking has a client.",
            code="import_mapping_incomplete",
        )
    return mapping


def parse_date(text: str) -> date:
    if re.fullmatch(r"\d{5}", text) and 30000 <= int(text) <= 70000:  # an Excel day number
        return date(1899, 12, 30) + timedelta(days=int(text))
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise ValueError("Use a date like 12/02/2027 (day first)")


def parse_paise(text: str) -> int:
    cleaned = re.sub(r"(?i)(₹|rs\.?|inr|/-|,|\s)", "", text)
    try:
        rupees = Decimal(cleaned)
    except InvalidOperation as exc:
        raise ValueError("Enter an amount in rupees, like 250000") from exc
    if rupees < 0 or not rupees.is_finite():
        raise ValueError("The amount can't be negative")
    return int((rupees * 100).quantize(Decimal(1)))


def tidy_name(text: str) -> str:
    """Start Case for a name typed all lower or all upper; a name with mixed case is left as typed."""
    text = " ".join(text.split())
    if text and (text.islower() or text.isupper()):
        return " ".join(w[:1].upper() + w[1:].lower() for w in text.split(" "))
    return text


def _today() -> date:
    return datetime.now(UTC).astimezone(IST).date()


@dataclass
class _Group:
    """The rows that make one booking (or one client, in a clients import)."""

    rows: list[int]
    values: dict[str, str] = field(default_factory=dict)
    functions: list[dict[str, Any]] = field(default_factory=list)
    payments: list[dict[str, Any]] = field(default_factory=list)
    errors: dict[int, str] = field(default_factory=dict)
    warnings: dict[int, list[str]] = field(default_factory=dict)
    # Decided against what's on file
    action: schemas.RowAction = "create"
    note: str = ""
    client_id: uuid.UUID | None = None
    client_key: str = ""
    client_body: dict[str, Any] | None = None
    order_body: booking_schemas.OrderCreate | None = None
    first_date: date | None = None


def _row_values(row: list[str], mapping: dict[str, int]) -> dict[str, str]:
    return {k: (row[i].strip() if i < len(row) else "") for k, i in mapping.items()}


def _label(loc: Any) -> str:
    where = str(loc[0]) if loc else "row"
    return {"full_name": "Name", "phone": "Mobile", "email": "Email", "gstin": "GSTIN"}.get(where, where)


def _first_error(exc: ValidationError) -> str:
    first = exc.errors()[0]
    return f"{_label(first['loc'])}: {first['msg']}"


@dataclass
class _Analysis:
    mode: schemas.ImportMode
    groups: list[_Group]
    report: schemas.ImportReport
    row_results: dict[int, schemas.ImportRowOut] = field(default_factory=dict)


async def _analyse(
    db: AsyncSession, ctx: StudioContext, table: Table, mapping: dict[str, int], mode: schemas.ImportMode
) -> _Analysis:
    _require(ctx, mode, set(mapping))
    limit = MAX_CLIENT_ROWS if mode == "clients" else MAX_BOOKING_ROWS
    if len(table.rows) > limit:
        raise UnprocessableError(
            f"The file has {len(table.rows)} rows; at most {limit} can be imported at once. "
            "Split it into smaller files.",
            code="import_too_many_rows",
        )
    # What's on file, to spot clients we already have
    by_phone: dict[str, uuid.UUID] = {}
    by_name: dict[str, list[uuid.UUID]] = {}
    for cid, name, phone in (
        await db.execute(
            select(Client.id, Client.full_name, Client.phone).where(Client.studio_id == ctx.studio_id)
        )
    ).all():
        if phone:
            by_phone[phone] = cid
        else:
            by_name.setdefault(name.casefold(), []).append(cid)

    groups = _group_rows(table, mapping, mode)
    for g in groups:
        _read_group(g, mode)

    if mode == "bookings":
        await _check_bookings(db, ctx, groups, by_phone, by_name)
    else:
        _check_clients(ctx, groups, by_phone)
    return _build_report(mode, groups)


def _group_rows(table: Table, mapping: dict[str, int], mode: str) -> list[_Group]:
    groups: list[_Group] = []
    by_ref: dict[str, _Group] = {}
    ref_col = mapping.get("booking_ref")
    for number, row in table.rows:
        vals = _row_values(row, mapping)
        for key in ("full_name", "bride_name", "groom_name", "contact1_name", "contact2_name"):
            if vals.get(key):
                vals[key] = tidy_name(vals[key])
        ref = vals.get("booking_ref", "") if mode == "bookings" and ref_col is not None else ""
        g = by_ref.get(ref.casefold()) if ref else None
        if g is None:
            g = _Group(rows=[])
            groups.append(g)
            if ref:
                by_ref[ref.casefold()] = g
        g.rows.append(number)
        for k, v in vals.items():
            if v and k not in g.values:
                g.values[k] = v
        _read_row(g, number, vals, mode)
    return groups


def _read_row(g: _Group, number: int, vals: dict[str, str], mode: str) -> None:
    """Function and payment parts are per row; a bad value marks the row."""
    if mode != "bookings":
        return
    fn_name, fn_date, venue = (
        vals.get("function_name", ""),
        vals.get("function_date", ""),
        vals.get("venue", ""),
    )
    if fn_name or fn_date or venue:
        fn: dict[str, Any] = {"name": fn_name or "Wedding", "venue": venue or None, "event_date": None}
        if fn_date:
            try:
                fn["event_date"] = parse_date(fn_date)
            except ValueError as exc:
                g.errors[number] = f"Function date: {exc}"
        g.functions.append(fn)
    amount = vals.get("paid_amount", "")
    if amount:
        try:
            paise = parse_paise(amount)
        except ValueError as exc:
            g.errors.setdefault(number, f"Amount received: {exc}")
            return
        if paise == 0:
            return
        paid_on = _today()
        if vals.get("paid_on"):
            try:
                paid_on = parse_date(vals["paid_on"])
            except ValueError as exc:
                g.errors.setdefault(number, f"Received on: {exc}")
                return
        else:
            g.warnings.setdefault(number, []).append("No received-on date: today's date is used")
        method_text = vals.get("paid_method", "")
        method = _METHODS.get(_norm(method_text)) if method_text else PaymentMethod.CASH
        if method is None:
            method = PaymentMethod.OTHER
            g.warnings.setdefault(number, []).append(f"Paid by “{method_text}” is saved as Other")
        elif not method_text:
            g.warnings.setdefault(number, []).append("No payment method: saved as Cash")
        g.payments.append({"row": number, "amount_paise": paise, "paid_on": paid_on, "method": method})
    elif vals.get("paid_on") or vals.get("paid_method"):
        g.warnings.setdefault(number, []).append("A payment date or method without an amount is ignored")


def _read_group(g: _Group, mode: str) -> None:
    """Checks the client (and, for bookings, the booking) parts of a group against the app's own rules."""
    first = g.rows[0]
    v = g.values
    body = {
        k: v[src]
        for k, src in (
            ("full_name", "full_name"),
            ("phone", "phone"),
            ("email", "email"),
            ("city", "city"),
            ("source", "source"),
            ("company", "company"),
            ("gstin", "gstin"),
            ("notes", "client_notes"),
        )
        if v.get(src)
    }
    if mode == "bookings" and "full_name" not in body and "phone" in body:
        body["full_name"] = body["phone"]  # replaced by the name on file when the mobile matches
        g.client_key = "name-from-phone"
    try:
        client = client_schemas.ClientCreate.model_validate(body)
    except ValidationError as exc:
        g.errors.setdefault(first, _first_error(exc))
        return
    g.client_body = client.model_dump(mode="json")
    if g.client_key == "name-from-phone":
        g.client_body["full_name"] = ""
    g.client_key = g.client_body.get("phone") or f"name:{(g.client_body.get('full_name') or '').casefold()}"
    if mode == "clients":
        return
    # Booking part
    contacts: list[booking_schemas.ContactIn] = []
    for n in ("1", "2"):
        name, phone = v.get(f"contact{n}_name", ""), v.get(f"contact{n}_phone", "")
        if not (name or phone):
            continue
        try:
            contacts.append(
                booking_schemas.ContactIn.model_validate(
                    {"name": name, "phone": phone, "relation": v.get(f"contact{n}_relation") or None}
                )
            )
        except ValidationError as exc:
            g.errors.setdefault(first, f"Family contact {n}: {exc.errors()[0]['msg']}")
    total = 0
    if v.get("total_amount"):
        try:
            total = parse_paise(v["total_amount"])
        except ValueError as exc:
            g.errors.setdefault(first, f"Total amount: {exc}")
    else:
        g.warnings.setdefault(first, []).append("No total amount: saved as ₹0")
    status = OrderStatus.CONFIRMED
    word = _norm(v.get("status", ""))
    if word in _CANCELLED:
        g.action, g.note = "skip", "Cancelled or lost bookings are not imported"
        return
    if word in _QUERY:
        status = OrderStatus.QUOTED
    elif word and word not in _BOOKED:
        g.errors.setdefault(first, "Status: use Booked or Query")
    if not g.functions:
        g.functions.append({"name": "Wedding", "venue": None, "event_date": None})
    dates = sorted(f["event_date"] for f in g.functions if f["event_date"])
    g.first_date = dates[0] if dates else None
    if sum(p["amount_paise"] for p in g.payments) > total and total > 0:
        g.warnings.setdefault(first, []).append("Payments received add up to more than the total amount")
    if g.errors:
        return
    title = v.get("title") or booking_schemas.suggested_title(v.get("bride_name"), v.get("groom_name"))
    title = title or f"{g.client_body.get('full_name') or 'Client'} wedding"
    try:
        g.order_body = booking_schemas.OrderCreate.model_validate(
            {
                "client_id": uuid.UUID(int=0),  # filled in once the client is known
                "title": title,
                "bride_name": v.get("bride_name") or None,
                "groom_name": v.get("groom_name") or None,
                "package_name": v.get("package_name") or None,
                "total_amount_paise": total,
                "status": status,
                "notes": v.get("booking_notes") or None,
                "contacts": [c.model_dump() for c in contacts],
                "functions": [
                    {"name": f["name"], "event_date": f["event_date"], "venue": f["venue"]}
                    for f in g.functions
                ],
                "acknowledge_clashes": True,
            }
        )
    except ValidationError as exc:
        g.errors.setdefault(first, _first_error(exc))


def _check_clients(ctx: StudioContext, groups: list[_Group], by_phone: dict[str, uuid.UUID]) -> None:
    seen: set[str] = set()
    for g in groups:
        if g.errors or g.client_body is None:
            continue
        try:
            _check_tax_id(ctx, g.client_body)
        except UnprocessableError as exc:
            g.errors[g.rows[0]] = exc.message
            continue
        phone = g.client_body.get("phone")
        if phone and (phone in by_phone or phone in seen):
            g.action, g.note = "skip", "A client with this mobile is already on file"
        else:
            g.note = "New client"
            if phone:
                seen.add(phone)


async def _check_bookings(
    db: AsyncSession,
    ctx: StudioContext,
    groups: list[_Group],
    by_phone: dict[str, uuid.UUID],
    by_name: dict[str, list[uuid.UUID]],
) -> None:
    # Match each group to a client already on file
    for g in groups:
        if g.errors or g.action == "skip" or g.client_body is None:
            continue
        phone = g.client_body.get("phone")
        name = (g.client_body.get("full_name") or "").casefold()
        if phone and phone in by_phone:
            g.client_id = by_phone[phone]
        elif not phone and len(by_name.get(name, [])) == 1:
            g.client_id = by_name[name][0]
        if g.client_id is None and not g.client_body.get("full_name"):
            g.errors[g.rows[0]] = "Name: this mobile isn't on file, so the client's name is needed"
    # Bookings the matched clients already have: same total and first date, or same title when undated
    ids = {g.client_id for g in groups if g.client_id}
    existing: set[tuple[Any, ...]] = set()
    numbers: dict[tuple[Any, ...], str] = {}
    if ids:
        first_date = (
            select(EventFunction.order_id, func.min(EventFunction.event_date).label("d"))
            .where(EventFunction.studio_id == ctx.studio_id)
            .group_by(EventFunction.order_id)
            .subquery()
        )
        for o in (
            await db.execute(
                select(Order.client_id, Order.title, Order.total_amount_paise, Order.number, first_date.c.d)
                .outerjoin(first_date, first_date.c.order_id == Order.id)
                .where(
                    Order.studio_id == ctx.studio_id,
                    Order.client_id.in_(ids),
                    Order.status.notin_([s.value for s in CLOSED_STATUSES]),
                )
            )
        ).all():
            key = _booking_key(o.client_id, o.d, o.title, o.total_amount_paise)
            existing.add(key)
            numbers[key] = o.number
    in_file: set[tuple[Any, ...]] = set()
    for g in groups:
        if g.errors or g.action == "skip" or g.order_body is None:
            continue
        who: Any = g.client_id or g.client_key
        key = _booking_key(who, g.first_date, g.order_body.title or "", g.order_body.total_amount_paise)
        if key in existing:
            g.action, g.note = "skip", f"Already on file as booking {numbers[key]}"
        elif key in in_file:
            g.action, g.note = "skip", "The same booking appears twice in this file"
        else:
            in_file.add(key)
            g.note = "New booking" + (" for a client already on file" if g.client_id else " and new client")


def _booking_key(who: Any, first_date: date | None, title: str, total: int) -> tuple[Any, ...]:
    """Same client and total, and the same first function date (or, with no dates, the same title)."""
    return (who, first_date, total, "" if first_date else title.casefold())


def _build_report(mode: schemas.ImportMode, groups: list[_Group]) -> _Analysis:
    rows: list[schemas.ImportRowOut] = []
    new_clients: set[str] = set()
    counts = {"cn": 0, "ce": 0, "cs": 0, "bn": 0, "bs": 0, "fn": 0, "pn": 0, "pp": 0, "bad": 0}
    for g in groups:
        bad = bool(g.errors)
        for n in g.rows:
            warnings = g.warnings.get(n, [])
            if n in g.errors:
                rows.append(
                    schemas.ImportRowOut(row=n, action="error", message=g.errors[n], warnings=warnings)
                )
                counts["bad"] += 1
            elif bad:
                first_bad = min(g.errors)
                rows.append(
                    schemas.ImportRowOut(
                        row=n,
                        action="error",
                        message=f"Not imported: row {first_bad} of the same booking has a problem",
                        warnings=warnings,
                    )
                )
                counts["bad"] += 1
            else:
                msg = g.note if n == g.rows[0] else "Part of the booking above"
                rows.append(schemas.ImportRowOut(row=n, action=g.action, message=msg, warnings=warnings))
        if bad or g.action == "skip":
            if g.action == "skip" and not bad:
                counts["cs" if mode == "clients" else "bs"] += 1
            continue
        if mode == "clients":
            counts["cn"] += 1
        else:
            counts["bn"] += 1
            if g.client_id:
                counts["ce"] += 1
            elif g.client_key not in new_clients:
                new_clients.add(g.client_key)
                counts["cn"] += 1
            counts["fn"] += len(g.functions)
            counts["pn"] += len(g.payments)
            counts["pp"] += sum(p["amount_paise"] for p in g.payments)
    rows.sort(key=lambda r: (r.action != "error", r.row))
    report = schemas.ImportReport(
        mode=mode,
        done=False,
        clients_new=counts["cn"],
        clients_existing=counts["ce"],
        clients_skipped=counts["cs"],
        bookings_new=counts["bn"],
        bookings_skipped=counts["bs"],
        functions=counts["fn"],
        payments=counts["pn"],
        payments_paise=counts["pp"],
        rows_with_problems=counts["bad"],
        rows=rows[:MAX_REPORT_ROWS],
        rows_truncated=len(rows) > MAX_REPORT_ROWS,
    )
    return _Analysis(mode=mode, groups=groups, report=report, row_results={r.row: r for r in rows})


async def preview(
    db: AsyncSession, ctx: StudioContext, table: Table, mapping: dict[str, int], mode: schemas.ImportMode
) -> schemas.ImportReport:
    return (await _analyse(db, ctx, table, mapping, mode)).report


async def run(
    db: AsyncSession, ctx: StudioContext, table: Table, mapping: dict[str, int], mode: schemas.ImportMode
) -> schemas.ImportReport:
    """Saves every row that passed, in one transaction. A booking that fails at the last moment is rolled
    back on its own (savepoint) and reported on its rows; the rest still go in."""
    plan = await _analyse(db, ctx, table, mapping, mode)
    created: list[schemas.ImportBookingOut] = []
    made_clients: dict[str, uuid.UUID] = {}
    for g in plan.groups:
        if g.errors or g.action != "create" or g.client_body is None:
            continue
        try:
            async with db.begin_nested():
                client_id = g.client_id or made_clients.get(g.client_key)
                if client_id is None:
                    client = Client(studio_id=ctx.studio_id, **g.client_body)
                    db.add(client)
                    await db.flush()
                    client_id = client.id
                if mode == "bookings":
                    assert g.order_body is not None
                    body = g.order_body.model_copy(update={"client_id": client_id})
                    out = await bookings.create_order(db, ctx, body, commit=False, skip_invoice=True)
                    for p in g.payments:
                        await billing.record_payment(
                            db,
                            ctx,
                            PaymentIn(
                                order_id=out.id,
                                amount_paise=p["amount_paise"],
                                method=p["method"],
                                paid_on=p["paid_on"],
                                notes="Imported from a spreadsheet",
                            ),
                            commit=False,
                        )
                    created.append(
                        schemas.ImportBookingOut(id=str(out.id), number=out.number, title=out.title)
                    )
            made_clients.setdefault(g.client_key, client_id)
        except (AppError, ValidationError, ValueError) as exc:
            message = getattr(exc, "message", None) or str(exc)
            g.errors[g.rows[0]] = message
    done = _build_report(mode, plan.groups).report
    done = done.model_copy(update={"done": True, "bookings": created[:50]})
    audit.record(
        db,
        "import.completed",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="import",
        data={
            "mode": mode,
            "clients_new": done.clients_new,
            "bookings_new": done.bookings_new,
            "payments": done.payments,
            "skipped": done.clients_skipped + done.bookings_skipped,
            "problems": done.rows_with_problems,
        },
    )
    await db.commit()
    return done
