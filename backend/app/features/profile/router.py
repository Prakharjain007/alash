"""Routes for the studio's public page: settings (signed in) and the page itself (public)."""

import uuid
from datetime import date, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, Request, Response, status

from app.core import rate_limit
from app.core.rate_limit import client_ip
from app.features.auth.dependencies import DbSession
from app.features.clients.service import studio_today
from app.features.profile import reviews
from app.features.profile import service as profile
from app.features.studios.dependencies import CurrentStudio

router = APIRouter(tags=["studio page"])
public_router = APIRouter(
    tags=["public"],
    dependencies=[Depends(rate_limit.ceiling_by_ip("public-profile", limit=300, window_seconds=600))],
)


@router.get("/profile", response_model=profile.StudioPageOut)
async def get_profile(studio: CurrentStudio, db: DbSession) -> profile.StudioPageOut:
    return await profile.get_profile(db, studio)


@router.put("/profile", response_model=profile.StudioPageOut)
async def save_profile(
    body: profile.StudioPageIn, studio: CurrentStudio, db: DbSession
) -> profile.StudioPageOut:
    return await profile.save_profile(db, studio, body)


@router.post("/profile/photos/upload", response_model=profile.PagePhotoTicket)
async def photo_upload(body: profile.PagePhotoUploadIn, studio: CurrentStudio) -> profile.PagePhotoTicket:
    return profile.photo_upload(studio, body)


@router.get("/profile/qr.svg", response_class=Response, responses={200: {"content": {"image/svg+xml": {}}}})
async def qr_svg(studio: CurrentStudio, db: DbSession) -> Response:
    return Response(
        content=await profile.qr_svg(db, studio),
        media_type="image/svg+xml",
        headers={"Content-Disposition": 'attachment; filename="studio-page-qr.svg"'},
    )


@router.get("/profile/funnel", response_model=profile.EnquiryFunnel)
async def funnel(
    studio: CurrentStudio, db: DbSession, start: date | None = None, end: date | None = None
) -> profile.EnquiryFunnel:
    end = end or studio_today(studio)  # the studio's own date: visits are counted on its local day
    start = start or end - timedelta(days=89)
    return await profile.funnel(db, studio, start, end)


@router.get("/profile/reviews", response_model=list[reviews.FamilyReviewOut])
async def family_reviews(studio: CurrentStudio, db: DbSession) -> list[reviews.FamilyReviewOut]:
    """Reviews families left on their booking links, pending ones first."""
    return await reviews.list_reviews(db, studio)


@router.post("/profile/reviews/{order_id}/{action}", response_model=reviews.FamilyReviewOut)
async def decide_review(
    order_id: uuid.UUID, action: Literal["approve", "hide"], studio: CurrentStudio, db: DbSession
) -> reviews.FamilyReviewOut:
    """Approve shows the review on the studio page; hide keeps it off."""
    return await reviews.decide(db, studio, order_id, action)


@public_router.get("/p/{slug}", response_model=profile.PublicStudioPage)
async def public_profile(slug: str, db: DbSession) -> profile.PublicStudioPage:
    return await profile.public_profile(db, slug)


@public_router.post("/p/{slug}/track", status_code=status.HTTP_204_NO_CONTENT)
async def track(slug: str, body: profile.PageTrackIn, request: Request, db: DbSession) -> Response:
    await profile.track(db, slug, body, client_ip(request))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@public_router.post("/p/{slug}/enquire", status_code=status.HTTP_202_ACCEPTED)
async def enquire(slug: str, body: profile.PageEnquiryIn, request: Request, db: DbSession) -> Response:
    """The Enquire form on the studio's public page; creates a lead tagged with the channel."""
    await profile.enquire(db, slug, body, client_ip(request))
    return Response(status_code=status.HTTP_202_ACCEPTED)
