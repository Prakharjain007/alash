"""The monthly GST report for the studio's accountant: output tax on invoices by the customer's
state, B2B or B2C and rate; input tax on suppliers' bills (suppliers with a GSTIN); and the net.

Indian studios only (GST). Amounts are integer paise. Cancelled invoices are left out. Credit notes
issued in the month are netted into their invoice's state, kind and rate (B6, 2026-12-11).
"""

import io
import uuid
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from openpyxl import Workbook
from openpyxl.styles import Font
from pydantic import BaseModel, EmailStr, Field, StringConstraints
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.errors import UnprocessableError
from app.core.permissions import Capability
from app.features.audit import service as audit
from app.features.billing import gst
from app.features.billing.models import CreditNote, Expense, Invoice, InvoiceStatus, Supplier
from app.features.clients.models import Client
from app.features.studios.dependencies import StudioContext
from app.features.studios.models import Studio
from app.integrations.messaging import get_email_sender

Month = Annotated[str, StringConstraints(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")]


class OutputRow(BaseModel):
    state_code: str
    state: str
    kind: Literal["B2B", "B2C"]
    rate: float
    invoices: int
    taxable_paise: int
    cgst_paise: int
    sgst_paise: int
    igst_paise: int


class InputRow(BaseModel):
    supplier_id: uuid.UUID
    supplier: str
    gstin: str
    bills: int
    amount_paise: int
    gst_paise: int


class GstReport(BaseModel):
    month: str
    output: list[OutputRow]
    input: list[InputRow]
    output_tax_paise: int
    input_tax_paise: int
    net_paise: int = Field(description="Output tax minus input tax credit; below zero carries forward")
    b2b_invoices: int
    b2c_invoices: int
    credit_notes: int = Field(
        default=0, description="Credit notes issued this month, netted into the output rows"
    )
    credit_tax_paise: int = Field(default=0, description="Output tax those credit notes reversed")
    auditor_email: str | None


class AuditorIn(BaseModel):
    auditor_email: EmailStr | None = None


def _bounds(month: str) -> tuple[date, date]:
    first = date.fromisoformat(f"{month}-01")
    nxt = (first.replace(day=28) + timedelta(days=4)).replace(day=1)
    return first, nxt - timedelta(days=1)


async def _require(db: AsyncSession, ctx: StudioContext) -> None:
    from app.features.subscriptions import entitlements

    ctx.require(Capability.FINANCE_READ)
    if ctx.studio.country != "IN":
        raise UnprocessableError("The GST report is for studios in India.", code="gst_not_applicable")
    await entitlements.require(db, ctx.studio_id, entitlements.Feature.FINANCE_REPORTS)


async def report(db: AsyncSession, ctx: StudioContext, month: str) -> GstReport:
    await _require(db, ctx)
    start, end = _bounds(month)
    invoices = (
        await db.execute(
            select(Invoice, Client.gstin)
            .join(Client, Client.id == Invoice.client_id)
            .where(
                Invoice.studio_id == ctx.studio_id,
                Invoice.issue_date.between(start, end),
                Invoice.status != InvoiceStatus.CANCELLED,
            )
            .options(selectinload(Invoice.lines))
        )
    ).all()
    buckets: dict[tuple[str, str, float], list[int]] = defaultdict(lambda: [0, 0, 0, 0, 0])
    b2b = b2c = 0
    for invoice, client_gstin in invoices:
        kind = "B2B" if client_gstin else "B2C"
        b2b += kind == "B2B"
        b2c += kind == "B2C"
        intra = invoice.igst_paise == 0
        by_rate: dict[float, list[int]] = defaultdict(lambda: [0, 0])
        for line in invoice.lines:
            by_rate[float(line.gst_rate)][0] += line.taxable_paise
            by_rate[float(line.gst_rate)][1] += line.tax_paise
        for rate, (taxable, tax) in by_rate.items():
            split = gst.totals([gst.LineAmounts(taxable, tax)], intra_state=intra)
            b = buckets[(invoice.place_of_supply, kind, rate)]
            b[0] += 1
            b[1] += split.subtotal_paise
            b[2] += split.cgst_paise
            b[3] += split.sgst_paise
            b[4] += split.igst_paise
    credits = (
        await db.execute(
            select(CreditNote, Invoice.place_of_supply, Client.gstin)
            .join(Invoice, Invoice.id == CreditNote.invoice_id)
            .join(Client, Client.id == CreditNote.client_id)
            .where(CreditNote.studio_id == ctx.studio_id, CreditNote.issue_date.between(start, end))
        )
    ).all()
    credit_tax = 0
    for note, place, client_gstin in credits:
        kind = "B2B" if client_gstin else "B2C"
        intra = note.igst_paise == 0
        for part in note.by_rate:
            split = gst.totals([gst.LineAmounts(int(part["taxable"]), int(part["tax"]))], intra_state=intra)
            b = buckets[(place, kind, float(part["rate"]))]
            b[1] -= split.subtotal_paise
            b[2] -= split.cgst_paise
            b[3] -= split.sgst_paise
            b[4] -= split.igst_paise
            credit_tax += split.cgst_paise + split.sgst_paise + split.igst_paise
    output = [
        OutputRow(
            state_code=code,
            state=gst.STATES.get(code, code),
            kind=kind,
            rate=rate,
            invoices=n,
            taxable_paise=taxable,
            cgst_paise=cgst,
            sgst_paise=sgst,
            igst_paise=igst,
        )
        for (code, kind, rate), (n, taxable, cgst, sgst, igst) in sorted(buckets.items())
    ]
    inputs: dict[uuid.UUID, InputRow] = {}
    for expense, supplier in (
        await db.execute(
            select(Expense, Supplier)
            .join(Supplier, Supplier.id == Expense.supplier_id)
            .where(
                Expense.studio_id == ctx.studio_id,
                Expense.spent_on.between(start, end),
                Expense.gst_paise > 0,
                Supplier.gstin.is_not(None),
            )
        )
    ).all():
        row = inputs.setdefault(
            supplier.id,
            InputRow(
                supplier_id=supplier.id,
                supplier=supplier.name,
                gstin=supplier.gstin or "",
                bills=0,
                amount_paise=0,
                gst_paise=0,
            ),
        )
        row.bills += 1
        row.amount_paise += expense.amount_paise
        row.gst_paise += expense.gst_paise
    out_tax = sum(r.cgst_paise + r.sgst_paise + r.igst_paise for r in output)
    in_tax = sum(r.gst_paise for r in inputs.values())
    return GstReport(
        month=month,
        output=output,
        input=sorted(inputs.values(), key=lambda r: r.supplier.lower()),
        output_tax_paise=out_tax,
        input_tax_paise=in_tax,
        net_paise=out_tax - in_tax,
        b2b_invoices=b2b,
        b2c_invoices=b2c,
        credit_notes=len(credits),
        credit_tax_paise=credit_tax,
        auditor_email=ctx.studio.auditor_email,
    )


def _r(paise: int) -> float:
    return round(paise / 100, 2)


def xlsx(r: GstReport) -> bytes:
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "Output GST"
    ws.append(["State", "B2B or B2C", "GST rate %", "Invoices", "Taxable value", "CGST", "SGST", "IGST"])
    for o in r.output:
        ws.append(
            [
                f"{o.state_code}-{o.state}",
                o.kind,
                o.rate,
                o.invoices,
                _r(o.taxable_paise),
                _r(o.cgst_paise),
                _r(o.sgst_paise),
                _r(o.igst_paise),
            ]
        )
    sheet = wb.create_sheet("Input tax credit")
    sheet.append(["Supplier", "GSTIN", "Bills", "Bill amount", "GST"])
    for i in r.input:
        name = f"'{i.supplier}" if i.supplier[:1] in "=+-@" else i.supplier
        sheet.append([name, i.gstin, i.bills, _r(i.amount_paise), _r(i.gst_paise)])
    summary = wb.create_sheet("Summary", 0)
    summary.append(["Month", r.month])
    summary.append(["Output GST", _r(r.output_tax_paise)])
    summary.append(["Input tax credit", _r(r.input_tax_paise)])
    summary.append(["Net GST", _r(r.net_paise)])
    summary.append(["B2B invoices", r.b2b_invoices])
    summary.append(["B2C invoices", r.b2c_invoices])
    for s in (summary, ws, sheet):
        for cell in s[1]:
            cell.font = Font(bold=True)
        for column in s.columns:
            width = max(len(str(c.value or "")) for c in column)
            s.column_dimensions[column[0].column_letter].width = min(max(12, width + 2), 40)
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


async def set_auditor(db: AsyncSession, ctx: StudioContext, data: AuditorIn) -> AuditorIn:
    ctx.require(Capability.BILLING_MANAGE)
    ctx.studio.auditor_email = str(data.auditor_email) if data.auditor_email else None
    audit.record(
        db,
        "billing.auditor_saved",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="studio",
        entity_id=ctx.studio_id,
    )
    await db.commit()
    return AuditorIn(auditor_email=ctx.studio.auditor_email)


def _summary_text(studio: str, r: GstReport) -> str:
    def rs(p: int) -> str:
        return f"Rs. {p / 100:,.2f}"

    lines = [
        f"GST summary for {r.month} from {studio}.",
        "",
        f"Output GST: {rs(r.output_tax_paise)} ({r.b2b_invoices} B2B and {r.b2c_invoices} B2C invoices)",
        f"Input tax credit: {rs(r.input_tax_paise)}",
        f"Net GST: {rs(r.net_paise)}",
        "",
        "By state and rate (taxable, CGST, SGST, IGST):",
    ]
    for o in r.output:
        lines.append(
            f"- {o.state}, {o.kind}, {o.rate:g}%: {rs(o.taxable_paise)}, {rs(o.cgst_paise)}, "
            f"{rs(o.sgst_paise)}, {rs(o.igst_paise)}"
        )
    if r.input:
        lines += ["", "Suppliers' bills with GST:"]
        lines += [f"- {i.supplier} ({i.gstin}): {i.bills} bills, GST {rs(i.gst_paise)}" for i in r.input]
    lines += ["", "The studio can download the Excel file from Studio Slate, Billing, Reports, GST."]
    return "\n".join(lines)


async def send_to_auditor(db: AsyncSession, ctx: StudioContext, month: str) -> None:
    ctx.require(Capability.BILLING_MANAGE)
    r = await report(db, ctx, month)
    if not r.auditor_email:
        raise UnprocessableError("Add your auditor's email first.", code="auditor_missing")
    await get_email_sender().send(
        to=r.auditor_email,
        subject=f"GST summary {r.month}: {ctx.studio.name}",
        text=_summary_text(ctx.studio.name, r),
    )
    audit.record(
        db,
        "billing.gst_sent_to_auditor",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="studio",
        entity_id=ctx.studio_id,
        data={"month": month},
    )
    await db.commit()


async def monthly_reminders(db: AsyncSession, now: datetime | None = None) -> int:
    """On the 5th (India time), one in-app reminder per Indian studio that invoiced last month."""
    from app.features.notifications.service import notify

    now = now or datetime.now(UTC)
    local = now.astimezone(ZoneInfo("Asia/Kolkata"))
    if local.day != 5:
        return 0
    last = (local.date().replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
    start, end = _bounds(last)
    due = await db.scalars(
        select(Studio).where(
            Studio.country == "IN",
            Studio.suspended_at.is_(None),
            (Studio.gst_reminded_month.is_(None)) | (Studio.gst_reminded_month != last),
            select(Invoice.id)
            .where(Invoice.studio_id == Studio.id, Invoice.issue_date.between(start, end))
            .exists(),
        )
    )
    count = 0
    for studio in due:
        notify(
            db,
            studio.id,
            "gst_reminder",
            f"GST for {date.fromisoformat(last + '-01'):%B %Y} is ready",
            "Check the GST report and send it to your auditor before filing.",
            f"/billing/reports?tab=gst&month={last}",
        )
        studio.gst_reminded_month = last
        count += 1
    await db.commit()
    return count
