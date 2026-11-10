"""Privacy and data rights (PRD N, DPDP Act): studio data export, studio deletion, account deletion.
Guest self-service erasure is in the guest app ("Forget me")."""

from fastapi import APIRouter, Response, status

from app.features.auth.cookies import clear_auth_cookies
from app.features.auth.dependencies import CurrentSession, DbSession
from app.features.privacy import schemas, service
from app.features.studios.dependencies import CurrentStudio

router = APIRouter(prefix="/privacy", tags=["privacy"])


@router.get("/export", response_class=Response, responses={200: {"content": {"application/zip": {}}}})
async def export_studio(studio: CurrentStudio, db: DbSession) -> Response:
    return Response(
        content=await service.export_studio(db, studio),
        media_type="application/zip",
        headers={"Content-Disposition": "attachment; filename=studio-data.zip"},
    )


@router.post("/delete-studio", status_code=status.HTTP_204_NO_CONTENT)
async def delete_studio(body: schemas.DeleteStudioIn, studio: CurrentStudio, db: DbSession) -> Response:
    """Deletes the studio and everything in it from our systems. Drive originals are untouched."""
    await service.delete_studio(db, studio, body)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/delete-account", status_code=status.HTTP_204_NO_CONTENT)
async def delete_account(ctx: CurrentSession, db: DbSession, response: Response) -> Response:
    await service.delete_account(db, ctx.user)
    clear_auth_cookies(response)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response
