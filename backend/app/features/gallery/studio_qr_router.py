"""Routes for the studio's one QR code (HTTP only; rules and queries in `studio_qr.py`)."""

from fastapi import APIRouter, Depends, Response

from app.core import rate_limit
from app.features.auth.dependencies import DbSession
from app.features.gallery import studio_qr as service
from app.features.studios.dependencies import CurrentStudio

router = APIRouter(prefix="/studio-qr", tags=["galleries"])
public_router = APIRouter(
    prefix="/s",
    tags=["public"],
    dependencies=[Depends(rate_limit.ceiling_by_ip("public-studio-qr", limit=600, window_seconds=600))],
)


@router.get("", response_model=service.StudioQrOut)
async def studio_qr(studio: CurrentStudio, db: DbSession) -> service.StudioQrOut:
    return await service.studio_qr(db, studio)


@router.get("/qr.svg", response_class=Response, responses={200: {"content": {"image/svg+xml": {}}}})
async def studio_qr_svg(studio: CurrentStudio, db: DbSession) -> Response:
    return Response(
        content=await service.studio_qr_svg(db, studio),
        media_type="image/svg+xml",
        headers={"Cache-Control": "private, max-age=3600"},
    )


@public_router.get("/{code}", response_model=service.StudioQrPage)
async def studio_qr_page(code: str, db: DbSession) -> service.StudioQrPage:
    """Public: the studio's live events that opted in, newest first."""
    return await service.public_page(db, code)
