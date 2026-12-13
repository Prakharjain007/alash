"""Platform super-admin (PRD P): studios, plans and packs, payments and refunds, usage and cost,
and audit search for support. Only users with `is_superadmin` reach these routes."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.core.errors import NotFoundError
from app.features.admin import schemas, service
from app.features.auth.dependencies import CurrentSession, DbSession
from app.features.auth.mfa import require_mfa
from app.features.auth.models import User


async def require_admin(ctx: CurrentSession) -> User:
    """Anyone who isn't a platform admin gets "not found", so the admin area's routes can't be
    told apart from ones that don't exist. Admins also need the authenticator-app step for this
    session (auth/mfa.py)."""
    if not ctx.user.is_superadmin:
        raise NotFoundError()
    require_mfa(ctx)
    return ctx.user


Admin = Annotated[User, Depends(require_admin)]
# Checked for the whole router as well, so a route added later can't miss it.
router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


@router.get("/overview", response_model=schemas.Overview)
async def overview(_: Admin, db: DbSession) -> schemas.Overview:
    return await service.overview(db)


@router.get("/insights", response_model=schemas.Insights)
async def insights(_: Admin, db: DbSession) -> schemas.Insights:
    return await service.insights(db)


@router.get("/studios", response_model=list[schemas.StudioRow])
async def studios(
    _: Admin,
    db: DbSession,
    q: Annotated[str | None, Query(max_length=100)] = None,
    show: schemas.StudioFilter | None = None,
) -> list[schemas.StudioRow]:
    return await service.list_studios(db, q, show)


@router.get("/studios/{studio_id}", response_model=schemas.StudioDetail)
async def studio_detail(studio_id: uuid.UUID, _: Admin, db: DbSession) -> schemas.StudioDetail:
    return await service.studio_detail(db, studio_id)


@router.patch("/studios/{studio_id}", response_model=schemas.StudioRow)
async def update_studio(
    studio_id: uuid.UUID, body: schemas.StudioPatch, admin: Admin, db: DbSession
) -> schemas.StudioRow:
    return await service.update_studio(db, admin, studio_id, body)


@router.get("/plans", response_model=list[schemas.PlanIn])
async def plans(_: Admin, db: DbSession) -> list[schemas.PlanIn]:
    return await service.list_plans(db)


@router.put("/plans", response_model=schemas.PlanIn)
async def save_plan(body: schemas.PlanIn, admin: Admin, db: DbSession) -> schemas.PlanIn:
    return await service.save_plan(db, admin, body)


@router.get("/packs", response_model=list[schemas.PackIn])
async def packs(_: Admin, db: DbSession) -> list[schemas.PackIn]:
    return await service.list_packs(db)


@router.put("/packs", response_model=schemas.PackIn)
async def save_pack(body: schemas.PackIn, admin: Admin, db: DbSession) -> schemas.PackIn:
    return await service.save_pack(db, admin, body)


@router.get("/payments", response_model=list[schemas.PaymentRow])
async def payments(_: Admin, db: DbSession) -> list[schemas.PaymentRow]:
    return await service.list_payments(db)


@router.post("/payments/{payment_id}/refund", response_model=schemas.PaymentRow)
async def refund(
    payment_id: uuid.UUID, body: schemas.RefundIn, admin: Admin, db: DbSession
) -> schemas.PaymentRow:
    return await service.refund(db, admin, payment_id, body)


@router.get("/usage", response_model=schemas.Usage)
async def usage(_: Admin, db: DbSession) -> schemas.Usage:
    return await service.usage(db)


@router.get("/audit", response_model=list[schemas.AuditRow])
async def audit_log(
    _: Admin,
    db: DbSession,
    studio_id: uuid.UUID | None = None,
    action: Annotated[str | None, Query(max_length=80)] = None,
    sign_ins: bool = False,
) -> list[schemas.AuditRow]:
    return await service.audit_log(db, studio_id, action, sign_ins)
