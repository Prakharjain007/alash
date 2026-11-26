import uuid
from typing import Annotated, Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query, Request, Response, status

from app.core import rate_limit
from app.features.auth.dependencies import DbSession
from app.features.faces.schemas import PersonOut
from app.features.gallery import public, schemas, service
from app.features.gallery.models import Mark
from app.features.studios.dependencies import CurrentStudio

router = APIRouter(prefix="/galleries", tags=["galleries"])
public_router = APIRouter(
    prefix="/g",
    tags=["public gallery"],
    # per-IP ceiling; generous because a whole venue can share one IP
    dependencies=[Depends(rate_limit.ceiling_by_ip("public-gallery", limit=3000, window_seconds=600))],
)


def _file(name: str, data: bytes, media_type: str) -> Response:
    return Response(
        content=data,
        media_type=media_type,
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}",
            "Cache-Control": "private, no-store",
        },
    )


# --- studio --------------------------------------------------------------------------------


@router.get("/stalled", response_model=list[schemas.StalledSelection])
async def stalled(studio: CurrentStudio, db: DbSession) -> list[schemas.StalledSelection]:
    """Selectors with an open selection and no new pick for 7 days."""
    return await service.stalled_selections(db, studio)


@router.get("/orders/{order_id}", response_model=schemas.GalleryOut)
async def get_gallery(order_id: uuid.UUID, studio: CurrentStudio, db: DbSession) -> schemas.GalleryOut:
    return await service.get_gallery(db, studio, order_id)


@router.patch("/orders/{order_id}", response_model=schemas.GalleryOut)
async def update_gallery(
    order_id: uuid.UUID, body: schemas.GallerySettingsIn, studio: CurrentStudio, db: DbSession
) -> schemas.GalleryOut:
    return await service.update_gallery(db, studio, order_id, body)


@router.post(
    "/orders/{order_id}/selectors",
    response_model=schemas.GalleryOut,
    status_code=status.HTTP_201_CREATED,
)
async def add_selector(
    order_id: uuid.UUID, body: schemas.SelectorIn, studio: CurrentStudio, db: DbSession
) -> schemas.GalleryOut:
    return await service.add_selector(db, studio, order_id, body)


@router.put("/orders/{order_id}/selectors/{selector_id}", response_model=schemas.GalleryOut)
async def update_selector(
    order_id: uuid.UUID,
    selector_id: uuid.UUID,
    body: schemas.SelectorIn,
    studio: CurrentStudio,
    db: DbSession,
    reopen: bool = False,
) -> schemas.GalleryOut:
    return await service.update_selector(db, studio, order_id, selector_id, body, reopen)


@router.post("/orders/{order_id}/selectors/{selector_id}/reset-link", response_model=schemas.GalleryOut)
async def reset_selector_link(
    order_id: uuid.UUID, selector_id: uuid.UUID, studio: CurrentStudio, db: DbSession
) -> schemas.GalleryOut:
    return await service.reset_selector_link(db, studio, order_id, selector_id)


@router.delete("/orders/{order_id}/selectors/{selector_id}", response_model=schemas.GalleryOut)
async def remove_selector(
    order_id: uuid.UUID, selector_id: uuid.UUID, studio: CurrentStudio, db: DbSession
) -> schemas.GalleryOut:
    return await service.remove_selector(db, studio, order_id, selector_id)


@router.get("/orders/{order_id}/picks", response_model=list[schemas.PhotoPicks])
async def merged_picks(order_id: uuid.UUID, studio: CurrentStudio, db: DbSession) -> list[schemas.PhotoPicks]:
    return await service.merged_picks(db, studio, order_id)


@router.get(
    "/orders/{order_id}/report",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
)
async def report(order_id: uuid.UUID, studio: CurrentStudio, db: DbSession) -> Response:
    name, data = await service.report_pdf(db, studio, order_id)
    return _file(name, data, "application/pdf")


@router.post("/orders/{order_id}/export", response_model=schemas.ExportOut)
async def export(order_id: uuid.UUID, studio: CurrentStudio, db: DbSession) -> schemas.ExportOut:
    return await service.export_to_drive(db, studio, order_id)


# --- public (clients and guests) ----------------------------------------------------------


@public_router.get("/{code}", response_model=schemas.PublicGallery)
async def gallery(code: str, request: Request, db: DbSession, s: str | None = None) -> schemas.PublicGallery:
    """`s` is the selection link's personal token, when the page was opened from one."""
    return await public.gallery_meta(db, code, request, s)


@public_router.post("/{code}/access", status_code=status.HTTP_204_NO_CONTENT)
async def access(
    code: str, body: schemas.AccessIn, request: Request, response: Response, db: DbSession
) -> Response:
    await public.request_access(db, code, request, response, body)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@public_router.get("/{code}/folders/{folder_id}/photos", response_model=schemas.PublicPhotoPage)
async def photos(
    code: str,
    folder_id: uuid.UUID,
    request: Request,
    db: DbSession,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    mark: Mark | None = None,
    person: uuid.UUID | None = None,
) -> schemas.PublicPhotoPage:
    return await public.photos(db, code, request, folder_id, offset, limit, mark, person)


@public_router.put("/{code}/picks/{photo_id}", response_model=schemas.PickOut)
async def set_pick(
    code: str, photo_id: uuid.UUID, body: schemas.PickIn, request: Request, db: DbSession
) -> schemas.PickOut:
    return await public.set_pick(db, code, request, photo_id, body)


@public_router.post("/{code}/submit", response_model=schemas.Me)
async def submit(code: str, request: Request, db: DbSession) -> schemas.Me:
    return await public.submit(db, code, request)


@public_router.get("/{code}/family", response_model=list[schemas.FamilyMember])
async def family(code: str, request: Request, db: DbSession) -> list[schemas.FamilyMember]:
    """Family selectors the couple invited, with their links (the couple's link only)."""
    return await public.family(db, code, request)


@public_router.post(
    "/{code}/family",
    response_model=list[schemas.FamilyMember],
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit.ceiling_by_ip("gallery-family", limit=30, window_seconds=3600))],
)
async def add_family(
    code: str, body: schemas.FamilyIn, request: Request, db: DbSession
) -> list[schemas.FamilyMember]:
    return await public.add_family(db, code, request, body)


@public_router.get(
    "/{code}/photos/{photo_id}/download",
    response_model=schemas.DownloadOut,
    responses={200: {"content": {"image/jpeg": {}}}},
)
async def download(
    code: str,
    photo_id: uuid.UUID,
    request: Request,
    db: DbSession,
    size: Literal["social", "web", "original"] = "web",
) -> Response | schemas.DownloadOut:
    result = await public.download(db, code, request, photo_id, size)
    if isinstance(result, tuple):
        return _file(*result)
    return result


@public_router.get("/{code}/zip", response_model=schemas.ZipOut)
async def zip_download(
    code: str,
    request: Request,
    db: DbSession,
    folder_id: uuid.UUID | None = None,
    marked: bool = False,
) -> schemas.ZipOut:
    """Ask until `ready`, then open `url` (a short-lived storage link)."""
    return await public.zip_folder(db, code, request, folder_id, marked)


@public_router.get("/{code}/people", response_model=list[PersonOut])
async def people(code: str, request: Request, db: DbSession) -> list[object]:
    return await public.people(db, code, request)
