import json
import uuid
from urllib.parse import quote

from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import BaseModel

from app.core import rate_limit
from app.features.auth.dependencies import DbSession
from app.features.studios.dependencies import CurrentStudio
from app.features.subscriptions import service

router = APIRouter(prefix="/subscription", tags=["subscription"])
webhook_router = APIRouter(
    prefix="/webhooks",
    tags=["webhooks"],
    dependencies=[Depends(rate_limit.ceiling_by_ip("webhook", limit=600, window_seconds=60))],
)


class PlanCheckoutIn(BaseModel):
    plan_code: str


class PackCheckoutIn(BaseModel):
    pack_code: str


@router.get("", response_model=service.SubscriptionOut)
async def get_subscription(studio: CurrentStudio, db: DbSession) -> service.SubscriptionOut:
    return await service.status(db, studio)


@router.post("/checkout", response_model=service.CheckoutOut)
async def checkout_plan(body: PlanCheckoutIn, studio: CurrentStudio, db: DbSession) -> service.CheckoutOut:
    return await service.checkout_plan(db, studio, body.plan_code)


@router.post("/ai-packs/checkout", response_model=service.CheckoutOut)
async def checkout_pack(body: PackCheckoutIn, studio: CurrentStudio, db: DbSession) -> service.CheckoutOut:
    return await service.checkout_pack(db, studio, body.pack_code)


@router.post("/verify", response_model=service.SubscriptionOut)
async def verify(body: service.VerifyIn, studio: CurrentStudio, db: DbSession) -> service.SubscriptionOut:
    return await service.verify(db, studio, body)


@router.get("/payments", response_model=list[service.PlatformPaymentOut])
async def payments(studio: CurrentStudio, db: DbSession) -> list[service.PlatformPaymentOut]:
    return await service.payments(db, studio)


@router.get(
    "/payments/{payment_id}/invoice",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
)
async def invoice(payment_id: uuid.UUID, studio: CurrentStudio, db: DbSession) -> Response:
    name, data = await service.invoice_pdf(db, studio, payment_id)
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"},
    )


@webhook_router.post("/razorpay", status_code=status.HTTP_204_NO_CONTENT)
async def razorpay_webhook(request: Request, db: DbSession) -> Response:
    """Verified against the raw body; each event id is processed once (ADR 0011)."""
    body = await request.body()
    await service.handle_webhook(
        db, body, request.headers.get("x-razorpay-signature", ""), json.loads(body or b"{}")
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
