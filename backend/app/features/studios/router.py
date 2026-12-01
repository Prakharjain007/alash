from fastapi import APIRouter, status

from app.features.auth.dependencies import CurrentSession, DbSession
from app.features.studios import schemas, service, whatsapp_sender
from app.features.studios.dependencies import CurrentStudio

router = APIRouter(prefix="/studios", tags=["studios"])


@router.post("", response_model=schemas.StudioOut, status_code=status.HTTP_201_CREATED)
async def create_studio(body: schemas.StudioCreate, ctx: CurrentSession, db: DbSession) -> schemas.StudioOut:
    return service.to_out(await service.create_studio(db, ctx, body))


@router.get("/mine", response_model=list[schemas.MyStudioOut])
async def my_studios(ctx: CurrentSession, db: DbSession) -> list[schemas.MyStudioOut]:
    return await service.list_my_studios(db, ctx.user.id)


@router.get("/current", response_model=schemas.StudioOut)
async def current_studio(studio: CurrentStudio) -> schemas.StudioOut:
    return service.to_out(studio.studio)


@router.patch("/current", response_model=schemas.StudioOut)
async def update_current(
    body: schemas.StudioUpdate, studio: CurrentStudio, db: DbSession
) -> schemas.StudioOut:
    return service.to_out(await service.update_studio(db, studio, body))


@router.post("/current/logo/upload", response_model=schemas.LogoUploadOut)
async def logo_upload_url(body: schemas.LogoUploadRequest, studio: CurrentStudio) -> schemas.LogoUploadOut:
    return service.logo_upload(studio, body)


@router.put("/current/logo", response_model=schemas.StudioOut)
async def confirm_logo(body: schemas.LogoConfirm, studio: CurrentStudio, db: DbSession) -> schemas.StudioOut:
    return service.to_out(await service.confirm_logo(db, studio, body.key))


@router.post("/current/onboarding/complete", response_model=schemas.StudioOut)
async def complete_onboarding(studio: CurrentStudio, db: DbSession) -> schemas.StudioOut:
    return service.to_out(await service.complete_onboarding(db, studio))


@router.get("/current/whatsapp", response_model=whatsapp_sender.WhatsAppSenderOut)
async def whatsapp_status(studio: CurrentStudio) -> whatsapp_sender.WhatsAppSenderOut:
    """Whether messages go from the studio's own WhatsApp Business number."""
    return await whatsapp_sender.get_sender(studio)


@router.put("/current/whatsapp", response_model=whatsapp_sender.WhatsAppSenderOut)
async def whatsapp_connect(
    body: whatsapp_sender.WhatsAppSenderIn, studio: CurrentStudio, db: DbSession
) -> whatsapp_sender.WhatsAppSenderOut:
    return await whatsapp_sender.connect(db, studio, body)


@router.delete("/current/whatsapp", response_model=whatsapp_sender.WhatsAppSenderOut)
async def whatsapp_disconnect(studio: CurrentStudio, db: DbSession) -> whatsapp_sender.WhatsAppSenderOut:
    return await whatsapp_sender.disconnect(db, studio)
