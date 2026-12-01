import uuid

from fastapi import APIRouter, Depends, Response, status

from app.core import rate_limit
from app.features.auth.dependencies import CurrentSession, DbSession
from app.features.studios.dependencies import CurrentStudio
from app.features.team import schemas, service

router = APIRouter(tags=["team"])


@router.get("/team/members", response_model=list[schemas.MemberOut])
async def list_members(studio: CurrentStudio, db: DbSession) -> list[schemas.MemberOut]:
    return await service.list_members(db, studio)


@router.patch("/team/members/{membership_id}", response_model=schemas.MemberOut)
async def change_role(
    membership_id: uuid.UUID, body: schemas.MemberUpdate, studio: CurrentStudio, db: DbSession
) -> schemas.MemberOut:
    return await service.change_role(db, studio, membership_id, body.role)


@router.put("/team/members/{membership_id}/access", response_model=schemas.MemberOut)
async def set_access(
    membership_id: uuid.UUID, body: schemas.AccessUpdate, studio: CurrentStudio, db: DbSession
) -> schemas.MemberOut:
    """Which sections this member may see and change. Send null to use their role's defaults."""
    return await service.set_access(db, studio, membership_id, body)


@router.delete("/team/members/{membership_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_member(membership_id: uuid.UUID, studio: CurrentStudio, db: DbSession) -> Response:
    await service.remove_member(db, studio, membership_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/team/invitations", response_model=list[schemas.InvitationOut])
async def list_invitations(studio: CurrentStudio, db: DbSession) -> list[schemas.InvitationOut]:
    return await service.list_invitations(db, studio)


@router.post("/team/invitations", response_model=schemas.InvitationOut, status_code=status.HTTP_201_CREATED)
async def invite(
    body: schemas.InvitationCreate, studio: CurrentStudio, db: DbSession
) -> schemas.InvitationOut:
    return await service.invite(db, studio, body)


@router.delete("/team/invitations/{invitation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_invitation(invitation_id: uuid.UUID, studio: CurrentStudio, db: DbSession) -> Response:
    await service.revoke_invitation(db, studio, invitation_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/invitations/{token}",
    response_model=schemas.InvitationPreview,
    dependencies=[Depends(rate_limit.limit_by_ip("invitation", limit=60, window_seconds=3600))],
)
async def preview_invitation(token: str, db: DbSession) -> schemas.InvitationPreview:
    return await service.preview_invitation(db, token)


@router.post(
    "/invitations/{token}/accept",
    response_model=schemas.InvitationAccepted,
    dependencies=[Depends(rate_limit.limit_by_ip("invitation", limit=60, window_seconds=3600))],
)
async def accept_invitation(token: str, ctx: CurrentSession, db: DbSession) -> schemas.InvitationAccepted:
    return await service.accept_invitation(db, ctx, token)
