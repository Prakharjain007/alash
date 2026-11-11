"""Routes for CRM (tasks, leads), growth (portfolio, referral, analytics) and Excel exports."""

import io
import uuid
from urllib.parse import quote

import segno
from fastapi import APIRouter, Depends, Request, Response, status

from app.core import rate_limit
from app.core.config import get_settings
from app.core.rate_limit import client_ip
from app.features.auth.dependencies import DbSession
from app.features.crm import service as crm
from app.features.exports import service as exports
from app.features.gallery import public as gallery_public
from app.features.growth import service as growth
from app.features.studios.dependencies import CurrentStudio

router = APIRouter(tags=["crm and growth"])
public_router = APIRouter(
    tags=["public"],
    dependencies=[Depends(rate_limit.ceiling_by_ip("public-portfolio", limit=300, window_seconds=600))],
)

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _xlsx(name: str, data: bytes) -> Response:
    return Response(
        content=data,
        media_type=XLSX,
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"},
    )


# --- tasks and leads -------------------------------------------------------------------------


@router.get("/tasks", response_model=list[crm.TaskOut])
async def list_tasks(
    studio: CurrentStudio,
    db: DbSession,
    client_id: uuid.UUID | None = None,
    order_id: uuid.UUID | None = None,
    include_done: bool = False,
) -> list[crm.TaskOut]:
    return await crm.list_tasks(db, studio, client_id=client_id, order_id=order_id, include_done=include_done)


@router.post("/tasks", response_model=crm.TaskOut, status_code=status.HTTP_201_CREATED)
async def create_task(body: crm.TaskIn, studio: CurrentStudio, db: DbSession) -> crm.TaskOut:
    return await crm.save_task(db, studio, body)


@router.put("/tasks/{task_id}", response_model=crm.TaskOut)
async def update_task(
    task_id: uuid.UUID, body: crm.TaskIn, studio: CurrentStudio, db: DbSession
) -> crm.TaskOut:
    return await crm.save_task(db, studio, body, task_id)


@router.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_task(task_id: uuid.UUID, studio: CurrentStudio, db: DbSession) -> Response:
    await crm.delete_task(db, studio, task_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/leads", response_model=list[crm.LeadOut])
async def list_leads(studio: CurrentStudio, db: DbSession) -> list[crm.LeadOut]:
    return await crm.list_leads(db, studio)


@router.patch("/leads/{lead_id}", response_model=crm.LeadOut)
async def update_lead(
    lead_id: uuid.UUID, body: crm.LeadUpdate, studio: CurrentStudio, db: DbSession
) -> crm.LeadOut:
    return await crm.update_lead(db, studio, lead_id, body)


@router.post("/leads/{lead_id}/convert", response_model=crm.LeadOut)
async def convert_lead(lead_id: uuid.UUID, studio: CurrentStudio, db: DbSession) -> crm.LeadOut:
    return await crm.convert_lead(db, studio, lead_id)


# --- portfolio, referral, analytics, exports --------------------------------------------------


@router.get("/portfolio", response_model=growth.PortfolioOut)
async def get_portfolio(studio: CurrentStudio, db: DbSession) -> growth.PortfolioOut:
    return await growth.get_portfolio(db, studio)


@router.patch("/portfolio", response_model=growth.PortfolioOut)
async def update_portfolio(
    body: growth.PortfolioSettings, studio: CurrentStudio, db: DbSession
) -> growth.PortfolioOut:
    return await growth.update_portfolio(db, studio, body)


@router.get(
    "/portfolio/qr.svg",
    response_class=Response,
    responses={200: {"content": {"image/svg+xml": {}}}},
)
async def portfolio_qr(studio: CurrentStudio, db: DbSession) -> Response:
    portfolio = await growth.get_portfolio(db, studio)
    buffer = io.BytesIO()
    segno.make(portfolio.url or get_settings().frontend_url, error="m").save(
        buffer, kind="svg", scale=8, border=2, dark="#1b2340"
    )
    return Response(content=buffer.getvalue(), media_type="image/svg+xml")


@router.get("/referral", response_model=growth.ReferralOut)
async def referral(studio: CurrentStudio, db: DbSession) -> growth.ReferralOut:
    return await growth.referral(db, studio)


@router.get("/analytics/orders/{order_id}", response_model=growth.EventInsights)
async def insights(order_id: uuid.UUID, studio: CurrentStudio, db: DbSession) -> growth.EventInsights:
    return await growth.insights(db, studio, order_id)


@router.get("/exports/clients.xlsx", response_class=Response, responses={200: {"content": {XLSX: {}}}})
async def export_clients(studio: CurrentStudio, db: DbSession) -> Response:
    return _xlsx("clients.xlsx", await exports.clients_xlsx(db, studio))


@router.get(
    "/exports/orders/{order_id}/selections.xlsx",
    response_class=Response,
    responses={200: {"content": {XLSX: {}}}},
)
async def export_selections(order_id: uuid.UUID, studio: CurrentStudio, db: DbSession) -> Response:
    return _xlsx("selections.xlsx", await exports.selections_xlsx(db, studio, order_id))


@router.get(
    "/exports/orders/{order_id}/views.xlsx",
    response_class=Response,
    responses={200: {"content": {XLSX: {}}}},
)
async def export_views(order_id: uuid.UUID, studio: CurrentStudio, db: DbSession) -> Response:
    return _xlsx("gallery-activity.xlsx", await exports.views_xlsx(db, studio, order_id))


# --- public: portfolio and Enquire --------------------------------------------------------------


@public_router.get("/public/studios/{slug}", response_model=growth.PortfolioOut)
async def public_portfolio(slug: str, db: DbSession) -> growth.PortfolioOut:
    return await growth.public_portfolio(db, slug)


@public_router.post("/public/studios/{slug}/enquiries", status_code=status.HTTP_202_ACCEPTED)
async def portfolio_enquiry(slug: str, body: crm.EnquiryIn, request: Request, db: DbSession) -> Response:
    studio = await growth.published_studio(db, slug)
    await crm.record_enquiry(db, studio, body, "portfolio", slug, client_ip(request))
    return Response(status_code=status.HTTP_202_ACCEPTED)


@public_router.post("/g/{code}/enquire", status_code=status.HTTP_202_ACCEPTED)
async def gallery_enquiry(code: str, body: crm.EnquiryIn, request: Request, db: DbSession) -> Response:
    """The Enquire button in galleries: guests and families asking about their own events."""
    access = await gallery_public.load(db, code, request)
    await crm.record_enquiry(db, access.studio, body, "gallery", access.gallery.code, client_ip(request))
    return Response(status_code=status.HTTP_202_ACCEPTED)


@public_router.post("/guest/{guest_code}/enquire", status_code=status.HTTP_202_ACCEPTED)
async def guest_enquiry(guest_code: str, body: crm.EnquiryIn, request: Request, db: DbSession) -> Response:
    """The Enquire button on the guest selfie page (guests are the studio's next clients)."""
    gallery_code, studio = await growth.guest_page_studio(db, guest_code)
    await crm.record_enquiry(db, studio, body, "guest", gallery_code, client_ip(request))
    return Response(status_code=status.HTTP_202_ACCEPTED)
