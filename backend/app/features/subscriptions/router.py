import uuid
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query, Request, Response, status

from app.core import rate_limit
from app.features.auth.dependencies import DbSession
from app.features.studios.dependencies import CurrentStudio
from app.features.subscriptions import ai_credits, service
from app.features.subscriptions.schemas import (
    AiCreditsOut,
    CatalogueOut,
    ChangeQuoteOut,
    CheckoutOut,
    PackCheckoutIn,
    PlanCheckoutIn,
    PlatformPaymentOut,
    SubscriptionOut,
    VerifyIn,
)

router = APIRouter(prefix="/subscription", tags=["subscription"])
public_router = APIRouter(
    prefix="/plans",
    tags=["plans"],
    dependencies=[Depends(rate_limit.ceiling_by_ip("public-plans", limit=300, window_seconds=600))],
)
webhook_router = APIRouter(
    prefix="/webhooks",
    tags=["webhooks"],
    dependencies=[Depends(rate_limit.ceiling_by_ip("webhook", limit=600, window_seconds=60))],
)


@public_router.get("", response_model=CatalogueOut)
async def plan_catalogue(db: DbSession) -> CatalogueOut:
    """Public plans, AI packs and trial length for the pricing page. Prices come from the database."""
    return await service.catalogue(db)


@router.get("", response_model=SubscriptionOut)
async def get_subscription(studio: CurrentStudio, db: DbSession) -> SubscriptionOut:
    return await service.status(db, studio)


@router.get("/ai-credits", response_model=AiCreditsOut)
async def get_ai_credits(studio: CurrentStudio, db: DbSession) -> AiCreditsOut:
    """AI credits used this month, the plan's monthly credits, the add-on balance and reset date."""
    return AiCreditsOut.model_validate(await ai_credits.status(db, studio.studio_id, studio.studio.timezone))


@router.get("/quote", response_model=ChangeQuoteOut)
async def quote_plan(
    studio: CurrentStudio, db: DbSession, plan_code: str = Query(max_length=40)
) -> ChangeQuoteOut:
    """What choosing this plan would charge now, when it starts and when it renews."""
    return await service.quote(db, studio, plan_code)


@router.post("/checkout", response_model=CheckoutOut)
async def checkout_plan(body: PlanCheckoutIn, studio: CurrentStudio, db: DbSession) -> CheckoutOut:
    """Starts a Razorpay subscription checkout, or (Free) applies the plan with no payment."""
    return await service.checkout_plan(db, studio, body.plan_code)


@router.post("/cancel", response_model=SubscriptionOut)
async def cancel_plan(studio: CurrentStudio, db: DbSession) -> SubscriptionOut:
    """Stops renewal; the plan runs to the end of the paid period or trial."""
    return await service.cancel(db, studio)


@router.post("/ai-packs/checkout", response_model=CheckoutOut)
async def checkout_pack(body: PackCheckoutIn, studio: CurrentStudio, db: DbSession) -> CheckoutOut:
    return await service.checkout_pack(db, studio, body.pack_code)


@router.post("/verify", response_model=SubscriptionOut)
async def verify(body: VerifyIn, studio: CurrentStudio, db: DbSession) -> SubscriptionOut:
    return await service.verify(db, studio, body)


@router.get("/payments", response_model=list[PlatformPaymentOut])
async def payments(studio: CurrentStudio, db: DbSession) -> list[PlatformPaymentOut]:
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
        db,
        body,
        request.headers.get("x-razorpay-signature", ""),
        event_id=request.headers.get("x-razorpay-event-id", ""),
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
