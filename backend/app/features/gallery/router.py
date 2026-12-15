import uuid
from typing import Annotated, Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query, Request, Response, status

from app.core import rate_limit
from app.features.auth.dependencies import DbSession
from app.features.bookings.deliverables import PublicDeliverable
from app.features.faces.schemas import PersonOut
from app.features.gallery import public, renewals, schemas, service, videos, watermark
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


@router.get("/watermark", response_model=schemas.WatermarkOut)
async def get_watermark(studio: CurrentStudio) -> schemas.WatermarkOut:
    """How the studio's watermark looks."""
    return await watermark.get(studio)


@router.put("/watermark", response_model=schemas.WatermarkOut)
async def save_watermark(
    body: schemas.WatermarkStyle, studio: CurrentStudio, db: DbSession
) -> schemas.WatermarkOut:
    """Changes the watermark on every gallery that has it on; new image links carry it at once."""
    return await watermark.save(db, studio, body)


@router.get("/defaults", response_model=schemas.GalleryDefaults)
async def get_defaults(studio: CurrentStudio) -> schemas.GalleryDefaults:
    """Settings every new gallery starts with."""
    return await service.get_defaults(studio)


@router.put("/defaults", response_model=schemas.GalleryDefaults)
async def set_defaults(
    body: schemas.GalleryDefaults, studio: CurrentStudio, db: DbSession
) -> schemas.GalleryDefaults:
    """Changes the settings new galleries start with. Galleries made earlier keep their own."""
    return await service.set_defaults(db, studio, body)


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


@router.get("/orders/{order_id}/renewals", response_model=list[renewals.RenewalOut])
async def list_renewals(
    order_id: uuid.UUID, studio: CurrentStudio, db: DbSession
) -> list[renewals.RenewalOut]:
    return await renewals.list_renewals(db, studio, order_id)


@router.post("/renewals/{renewal_id}/confirm", response_model=list[renewals.RenewalOut])
async def confirm_renewal(
    renewal_id: uuid.UUID, studio: CurrentStudio, db: DbSession
) -> list[renewals.RenewalOut]:
    """The family's payment arrived: keep the gallery open longer and record the payment."""
    return await renewals.decide(db, studio, renewal_id, True)


@router.post("/renewals/{renewal_id}/decline", response_model=list[renewals.RenewalOut])
async def decline_renewal(
    renewal_id: uuid.UUID, studio: CurrentStudio, db: DbSession
) -> list[renewals.RenewalOut]:
    return await renewals.decide(db, studio, renewal_id, False)


@router.get("/orders/{order_id}/videos", response_model=list[videos.VideoOut])
async def list_videos(order_id: uuid.UUID, studio: CurrentStudio, db: DbSession) -> list[videos.VideoOut]:
    return await videos.list_videos(db, studio, order_id)


@router.post("/orders/{order_id}/videos/upload", response_model=videos.VideoTicket)
async def video_upload(
    order_id: uuid.UUID, body: videos.VideoUploadIn, studio: CurrentStudio, db: DbSession
) -> videos.VideoTicket:
    return await videos.upload_ticket(db, studio, order_id, body)


@router.post("/orders/{order_id}/videos", response_model=list[videos.VideoOut], status_code=201)
async def add_video(
    order_id: uuid.UUID, body: videos.VideoIn, studio: CurrentStudio, db: DbSession
) -> list[videos.VideoOut]:
    return await videos.add_video(db, studio, order_id, body)


@router.delete("/orders/{order_id}/videos/{video_id}", response_model=list[videos.VideoOut])
async def remove_video(
    order_id: uuid.UUID, video_id: uuid.UUID, studio: CurrentStudio, db: DbSession
) -> list[videos.VideoOut]:
    return await videos.remove_video(db, studio, order_id, video_id)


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


@router.post("/orders/{order_id}/export/cleanup", response_model=schemas.ExportCleanupOut)
async def export_cleanup(
    order_id: uuid.UUID, studio: CurrentStudio, db: DbSession
) -> schemas.ExportCleanupOut:
    """The studio has downloaded the selection: bin its Selected copies in Drive now."""
    return await service.cleanup_export(db, studio, order_id)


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
    favourites: bool = False,
) -> schemas.PublicPhotoPage:
    return await public.photos(db, code, request, folder_id, offset, limit, mark, person, favourites)


@public_router.get("/{code}/deliverables", response_model=list[PublicDeliverable])
async def public_deliverables(code: str, request: Request, db: DbSession) -> list[PublicDeliverable]:
    """Progress on the album, film and other deliverables the studio chose to show the family."""
    from app.features.bookings.deliverables import public_list

    return await public_list(db, code, request)


@public_router.get("/{code}/renewal", response_model=renewals.RenewalOffer)
async def renewal_offer(code: str, request: Request, db: DbSession) -> renewals.RenewalOffer:
    """Whether the family can pay to keep this gallery open longer, and how."""
    return await renewals.offer(db, code, request)


@public_router.post("/{code}/renewal", response_model=renewals.RenewalOffer)
async def request_renewal(
    code: str, body: renewals.RenewalIn, request: Request, db: DbSession
) -> renewals.RenewalOffer:
    """The family has paid the studio for a renewal; the studio confirms it."""
    return await renewals.request_renewal(db, code, request, body)


@public_router.get("/{code}/videos", response_model=list[videos.VideoOut])
async def public_videos(code: str, request: Request, db: DbSession) -> list[videos.VideoOut]:
    """The studio's films in this gallery, with short-lived links to play them."""
    return await videos.public_videos(db, code, request)


@public_router.get("/{code}/favourites", response_model=list[uuid.UUID])
async def favourites(code: str, request: Request, db: DbSession) -> list[uuid.UUID]:
    """Photos this family member hearted; private to them."""
    return await public.favourites(db, code, request)


@public_router.put("/{code}/favourites/{photo_id}", status_code=status.HTTP_204_NO_CONTENT)
async def set_favourite(
    code: str, photo_id: uuid.UUID, body: schemas.FavouriteIn, request: Request, db: DbSession
) -> Response:
    await public.set_favourite(db, code, request, photo_id, body.on)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@public_router.post("/{code}/favourites/select", response_model=schemas.FavouritesPicked)
async def favourites_to_picks(code: str, request: Request, db: DbSession) -> schemas.FavouritesPicked:
    """Use my favourites: marks them all Selected for the album."""
    return await public.favourites_to_picks(db, code, request)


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


@public_router.get("/{code}/photos/{photo_id}/download", response_model=schemas.DownloadOut)
async def download(
    code: str,
    photo_id: uuid.UUID,
    request: Request,
    db: DbSession,
    size: Literal["social", "web", "original"] = "web",
) -> schemas.DownloadOut:
    """A short-lived link to the photo; originals come straight from the studio's Google Drive."""
    return await public.download(db, code, request, photo_id, size)


@public_router.get("/{code}/zip", response_model=schemas.ZipOut)
async def zip_download(
    code: str,
    request: Request,
    db: DbSession,
    folder_id: uuid.UUID | None = None,
    marked: bool = False,
    scope: Literal["folder", "all", "picks", "favourites"] = "folder",
    part: Annotated[int, Query(ge=0, le=200)] = 0,
) -> schemas.ZipOut:
    """Web-size copies in a ZIP: ask until `ready`, then open `url` (a short-lived storage link).
    Sets over 300 photos come in `parts`; ask for each `part` in turn."""
    return await public.zip_folder(db, code, request, folder_id, marked, scope, part)


@public_router.get(
    "/{code}/drive-links",
    response_model=schemas.DriveLinkOut,
    dependencies=[Depends(rate_limit.ceiling_by_ip("gallery-drive-links", limit=120, window_seconds=3600))],
)
async def drive_links(
    code: str,
    request: Request,
    db: DbSession,
    scope: Literal["all", "picks", "favourites"] = "all",
) -> schemas.DriveLinkOut:
    """Originals, read-only from the studio's Google Drive (couple and family only). Ask until
    `status` is not "preparing"."""
    from app.features.gallery.drive_links import request_link

    return await request_link(db, code, request, scope)


@public_router.put(
    "/{code}/people/{person_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(rate_limit.ceiling_by_ip("gallery-people", limit=120, window_seconds=3600))],
)
async def name_person(
    code: str, person_id: uuid.UUID, body: schemas.PersonNameIn, request: Request, db: DbSession
) -> Response:
    await public.name_person(db, code, request, person_id, body.name)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@public_router.get("/{code}/people", response_model=list[PersonOut])
async def people(code: str, request: Request, db: DbSession) -> list[object]:
    return await public.people(db, code, request)
