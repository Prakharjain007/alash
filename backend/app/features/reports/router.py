from datetime import date

from fastapi import APIRouter, Response

from app.features.auth.dependencies import DbSession
from app.features.billing.router import Billing
from app.features.reports import gst_report, schemas, service

router = APIRouter(prefix="/reports", tags=["reports"])
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@router.get("/monthly", response_model=schemas.MonthlyReport)
async def monthly(ctx: Billing, db: DbSession, start: date, end: date) -> schemas.MonthlyReport:
    """Bookings, invoiced, received and spent per month."""
    return await service.monthly(db, ctx, start, end)


@router.get("/dues", response_model=schemas.DuesReport)
async def dues(ctx: Billing, db: DbSession) -> schemas.DuesReport:
    """What each client still owes today, largest first."""
    return await service.dues(db, ctx)


@router.get("/crew", response_model=schemas.CrewReport)
async def crew(ctx: Billing, db: DbSession, start: date, end: date) -> schemas.CrewReport:
    """Each crew member's functions, earnings, payments and what's still owed in the period."""
    return await service.crew(db, ctx, start, end)


@router.get("/bookings", response_model=schemas.BookingsReport)
async def bookings(ctx: Billing, db: DbSession, start: date, end: date) -> schemas.BookingsReport:
    """Bookings and queries whose first function falls in the period."""
    return await service.bookings(db, ctx, start, end)


@router.get("/gst", response_model=gst_report.GstReport)
async def gst(ctx: Billing, db: DbSession, month: gst_report.Month) -> gst_report.GstReport:
    """One month's GST: output tax by state, B2B/B2C and rate; input tax credit; the net."""
    return await gst_report.report(db, ctx, month)


@router.get("/gst.xlsx", response_class=Response, responses={200: {"content": {XLSX: {}}}})
async def gst_xlsx(ctx: Billing, db: DbSession, month: gst_report.Month) -> Response:
    data = gst_report.xlsx(await gst_report.report(db, ctx, month))
    return Response(
        data,
        media_type=XLSX,
        headers={"Content-Disposition": f'attachment; filename="gst-{month}.xlsx"'},
    )


@router.put("/gst/auditor", response_model=gst_report.AuditorIn)
async def gst_auditor(body: gst_report.AuditorIn, ctx: Billing, db: DbSession) -> gst_report.AuditorIn:
    return await gst_report.set_auditor(db, ctx, body)


@router.post("/gst/send", status_code=202)
async def gst_send(ctx: Billing, db: DbSession, month: gst_report.Month) -> Response:
    """Emails the month's GST summary to the saved auditor."""
    await gst_report.send_to_auditor(db, ctx, month)
    return Response(status_code=202)


@router.get("/{name}.xlsx", response_class=Response, responses={200: {"content": {XLSX: {}}}})
async def export(name: schemas.ReportName, ctx: Billing, db: DbSession, start: date, end: date) -> Response:
    """A report as an Excel file (the dues report ignores the dates: it's as of today)."""
    filename = f"{name}-{start.isoformat()}-to-{end.isoformat()}.xlsx"
    return Response(
        await service.xlsx(db, ctx, name, start, end),
        media_type=XLSX,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
