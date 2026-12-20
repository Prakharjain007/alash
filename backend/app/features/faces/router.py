"""Guest app endpoints (find my photos) and studio people / QR endpoints. HTTP only: cookies,
uploads and redirects here; rules and queries live in `guests.py`."""

import uuid
from typing import Annotated

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, EmailStr

from app.core import rate_limit
from app.core.config import get_settings
from app.core.errors import PayloadTooLargeError, UnprocessableError
from app.features.auth.dependencies import DbSession
from app.features.faces import guests, schemas, service
from app.features.faces.models import Guest
from app.features.gallery import public
from app.features.gallery.models import Gallery
from app.features.guest_brand import service as guest_brand
from app.features.studios.branding import hides_slate
from app.features.studios.dependencies import CurrentStudio
from app.features.studios.models import Studio
from app.features.subscriptions import entitlements

router = APIRouter(
    prefix="/guest",
    tags=["guest"],
    # per-IP ceiling; generous because a whole venue can share one IP
    dependencies=[Depends(rate_limit.ceiling_by_ip("public-guest", limit=2000, window_seconds=600))],
)
studio_router = APIRouter(prefix="/galleries", tags=["galleries"])

SELFIE_MAX_BYTES = 6 * 1024 * 1024


async def _guest(db: DbSession, request: Request, guest_code: str) -> tuple[Gallery, Studio, Guest]:
    """The guest on this browser, signed in or not."""
    gallery, studio = await guests.get_event(db, guest_code)
    cookie = request.cookies.get(public.guest_cookie_name(gallery.code), "")
    guest = guests.require_guest(await guests.guest_from_cookie(db, gallery, cookie))
    return gallery, studio, guest


def _warm(background: BackgroundTasks, gallery: Gallery) -> None:
    """Loads the event's faceprints after the response, while the guest gets to the selfie."""
    if gallery.ai_enabled:
        background.add_task(service.warm_event_index, gallery.order_id)


@router.get("/{guest_code}", response_model=schemas.GuestEvent)
async def event(
    guest_code: str, request: Request, db: DbSession, background: BackgroundTasks
) -> schemas.GuestEvent:
    gallery, studio = await guests.get_event(db, guest_code)
    cookie = request.cookies.get(public.guest_cookie_name(gallery.code), "")
    guest = await guests.guest_from_cookie(db, gallery, cookie)
    if guest and guest.consent_at:
        _warm(background, gallery)
    info = guests.event_info(gallery, studio, guest, hidden=await hides_slate(db, studio))
    info.indexing_pending = await guests.indexing_pending(db, gallery)
    info.look = await guest_brand.page_look(db, gallery, studio)
    if info.look is None and not await entitlements.has(db, studio.id, entitlements.Feature.CLIENT_BRANDING):
        info.studio_logo_url, info.brand_color = None, None
    info.ready_email_requested = bool(guest and guest.ready_email)
    info.starts_on, info.ends_on, info.venue = await guests.event_place(db, gallery)
    return info


class ReadyEmail(BaseModel):
    email: EmailStr


@router.post(
    "/{guest_code}/ready-email",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(rate_limit.limit_by_ip("guest-ready-email", limit=12, window_seconds=3600))],
)
async def ready_email(guest_code: str, body: ReadyEmail, request: Request, db: DbSession) -> Response:
    gallery, _, guest = await _guest(db, request, guest_code)
    if not guest.consent_at:
        raise UnprocessableError("Agree to photo search before requesting an email.", code="consent_required")
    if not await guests.indexing_pending(db, gallery):
        raise UnprocessableError(
            "This gallery no longer has photos waiting to be indexed. Refresh to check.",
            code="index_not_pending",
        )
    guest.ready_email = str(body.email)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{guest_code}/otp",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(rate_limit.limit_by_ip("guest-otp", limit=20, window_seconds=3600))],
)
async def request_code(guest_code: str, body: schemas.OtpIn, db: DbSession) -> Response:
    """Sends a 6-digit code on WhatsApp (guests sign in with WhatsApp, no app or password)."""
    _, studio = await guests.get_event(db, guest_code)
    await guests.send_code(db, studio, body.phone)
    return Response(status_code=status.HTTP_202_ACCEPTED)


@router.post(
    "/{guest_code}/verify",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(rate_limit.limit_by_ip("guest-verify", limit=30, window_seconds=900))],
)
async def verify_code(
    guest_code: str, body: schemas.VerifyIn, request: Request, response: Response, db: DbSession
) -> Response:
    gallery, _ = await guests.get_event(db, guest_code)
    cookie = request.cookies.get(public.guest_cookie_name(gallery.code), "")
    current = await guests.guest_from_cookie(db, gallery, cookie)
    guest = await guests.verify_code(db, gallery, body, current)
    public.grant(
        response, gallery, {"k": "guest", "u": str(guest.id)}, cookie=public.guest_cookie_name(gallery.code)
    )
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/{guest_code}/google", status_code=status.HTTP_302_FOUND, response_class=RedirectResponse)
async def google_start(guest_code: str, db: DbSession) -> RedirectResponse:
    return RedirectResponse(await guests.google_start_url(db, guest_code), status_code=302)


@router.get("/google/callback", status_code=status.HTTP_302_FOUND, response_class=RedirectResponse)
async def google_callback(
    request: Request, db: DbSession, code: str | None = None, state: str | None = None
) -> RedirectResponse:
    frontend = get_settings().frontend_url
    result = await guests.google_sign_in(db, code or "", state or "", dict(request.cookies))
    if result is None:
        return RedirectResponse(f"{frontend}/", status_code=302)
    guest_code, gallery, guest = result
    response = RedirectResponse(f"{frontend}/guest/{guest_code}", status_code=302)
    public.grant(
        response, gallery, {"k": "guest", "u": str(guest.id)}, cookie=public.guest_cookie_name(gallery.code)
    )
    return response


@router.post(
    "/{guest_code}/consent",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(rate_limit.limit_by_ip("guest-start", limit=60, window_seconds=3600))],
)
async def consent(
    guest_code: str,
    body: schemas.ConsentIn,
    request: Request,
    response: Response,
    db: DbSession,
    background: BackgroundTasks,
) -> Response:
    """The first step: agreeing starts the guest on this browser, with no sign-in."""
    gallery, _ = await guests.get_event(db, guest_code)
    cookie = request.cookies.get(public.guest_cookie_name(gallery.code), "")
    guest = await guests.guest_from_cookie(db, gallery, cookie)
    if not body.accept:
        raise UnprocessableError(
            "You need to agree before we can look for your photos.", code="consent_required"
        )
    if guest is None:
        guest = await guests.start_guest(db, gallery)
        public.grant(
            response,
            gallery,
            {"k": "guest", "u": str(guest.id)},
            cookie=public.guest_cookie_name(gallery.code),
        )
    await guests.give_consent(db, guest, True)
    _warm(background, gallery)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.post(
    "/{guest_code}/details",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(rate_limit.limit_by_ip("guest-details", limit=60, window_seconds=3600))],
)
async def details(guest_code: str, body: schemas.GuestDetailsIn, request: Request, db: DbSession) -> Response:
    """The details form the studio may ask for after consent, before the search."""
    gallery, _, guest = await _guest(db, request, guest_code)
    await guests.save_details(db, gallery, guest, body)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{guest_code}/match", response_model=schemas.MatchOut)
async def match(
    guest_code: str,
    request: Request,
    db: DbSession,
    selfie_front: Annotated[UploadFile, File()],
    liveness: Annotated[str, Form()],
    selfie_turn: Annotated[UploadFile | None, File()] = None,
) -> schemas.MatchOut:
    """Selfies are read into memory, matched within this one event and dropped, on success and on
    every error. They are never written to storage, the database or logs."""
    uploads = [u for u in (selfie_front, selfie_turn) if u is not None]
    selfies: list[bytes] = []
    try:
        gallery, _, guest = await _guest(db, request, guest_code)
        for upload in uploads:
            data = await upload.read(SELFIE_MAX_BYTES + 1)
            if len(data) > SELFIE_MAX_BYTES:
                raise PayloadTooLargeError()
            selfies.append(data)
        return await guests.match(db, gallery, guest, selfies, liveness)
    finally:
        selfies.clear()
        for upload in uploads:
            await upload.close()  # frees the request's copy now, not when the request object goes


@router.post("/{guest_code}/confirm", status_code=status.HTTP_204_NO_CONTENT)
async def confirm(guest_code: str, body: schemas.ConfirmIn, request: Request, db: DbSession) -> Response:
    gallery, _, guest = await _guest(db, request, guest_code)
    await service.confirm(db, guest, gallery.order_id, body.confirmed[:200], body.rejected[:200])
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{guest_code}/find-more", response_model=schemas.FindMoreOut)
async def find_more(guest_code: str, request: Request, db: DbSession) -> schemas.FindMoreOut:
    """'Find more of my photos': the guest's own photos search the event again; new finds are 'Maybe you'."""
    gallery, _, guest = await _guest(db, request, guest_code)
    return await guests.find_more(db, gallery, guest)


@router.get("/{guest_code}/photos", response_model=schemas.GuestPhotos)
async def photos(guest_code: str, request: Request, db: DbSession) -> schemas.GuestPhotos:
    gallery, studio, guest = await _guest(db, request, guest_code)
    return await guests.guest_photos(db, gallery, studio, guest)


@router.post("/{guest_code}/whatsapp", status_code=status.HTTP_202_ACCEPTED)
async def whatsapp_delivery(guest_code: str, request: Request, db: DbSession) -> Response:
    gallery, studio, guest = await _guest(db, request, guest_code)
    await guests.send_to_whatsapp(db, gallery, studio, guest, guest_code)
    return Response(status_code=status.HTTP_202_ACCEPTED)


@router.post("/{guest_code}/forget", status_code=status.HTTP_204_NO_CONTENT)
async def forget_me(guest_code: str, request: Request, response: Response, db: DbSession) -> Response:
    """Deletes this guest's account and matches (DPDP: right to erasure)."""
    gallery, _, guest = await _guest(db, request, guest_code)
    await guests.forget(db, guest)
    response.delete_cookie(public.guest_cookie_name(gallery.code), path="/")
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


# --- studio: people view and QR poster -------------------------------------------------------


@studio_router.get("/orders/{order_id}/people", response_model=list[schemas.PersonOut])
async def people(order_id: uuid.UUID, studio: CurrentStudio, db: DbSession) -> list[schemas.PersonOut]:
    return await guests.list_people(db, studio, order_id)


@studio_router.get("/orders/{order_id}/guests", response_model=list[schemas.GuestContact])
async def guest_contacts(
    order_id: uuid.UUID, studio: CurrentStudio, db: DbSession
) -> list[schemas.GuestContact]:
    """Guests who left their details, with their own 'may contact me' tick."""
    return await guests.guest_contacts(db, studio, order_id)


@studio_router.post("/orders/{order_id}/people/refresh", response_model=list[schemas.PersonOut])
async def refresh_people(
    order_id: uuid.UUID, studio: CurrentStudio, db: DbSession
) -> list[schemas.PersonOut]:
    return await guests.list_people(db, studio, order_id, refresh=True)


@studio_router.patch("/orders/{order_id}/people/{person_id}", status_code=status.HTTP_204_NO_CONTENT)
async def name_person(
    order_id: uuid.UUID, person_id: uuid.UUID, body: schemas.PersonIn, studio: CurrentStudio, db: DbSession
) -> Response:
    await guests.name_person(db, studio, order_id, person_id, body)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@studio_router.get(
    "/orders/{order_id}/qr.svg",
    response_class=Response,
    responses={200: {"content": {"image/svg+xml": {}}}},
)
async def qr(
    order_id: uuid.UUID,
    studio: CurrentStudio,
    db: DbSession,
    target: Annotated[str, Query(pattern="^(guest|gallery)$")] = "guest",
) -> Response:
    return Response(
        content=await guests.qr_svg(db, studio, order_id, target),
        media_type="image/svg+xml",
        headers={"Cache-Control": "private, max-age=3600"},
    )
