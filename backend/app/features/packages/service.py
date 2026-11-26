"""Premade packages: the studio's list, kept per studio and never shared across studios."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError
from app.core.permissions import Capability
from app.features.audit import service as audit
from app.features.packages import schemas
from app.features.packages.models import StudioPackage
from app.features.studios.dependencies import StudioContext


def to_out(ctx: StudioContext, p: StudioPackage) -> schemas.PackageOut:
    return schemas.PackageOut.model_validate(
        {
            "id": p.id,
            "name": p.name,
            "price_paise": p.price_paise if ctx.can(Capability.FINANCE_READ) else None,
            "description": p.description,
            "services": p.services or [],
            "deliverables": p.deliverables or [],
            "complimentary": p.complimentary or [],
            "add_ons": p.add_ons or [],
        }
    )


async def list_packages(db: AsyncSession, ctx: StudioContext) -> list[schemas.PackageOut]:
    if not (ctx.can(Capability.BOOKINGS_WRITE) or ctx.can(Capability.STUDIO_MANAGE)):
        ctx.require(Capability.BOOKINGS_WRITE)
    rows = await db.scalars(
        select(StudioPackage)
        .where(StudioPackage.studio_id == ctx.studio_id, StudioPackage.archived.is_(False))
        .order_by(StudioPackage.position, StudioPackage.name)
    )
    return [to_out(ctx, p) for p in rows]


async def get_package(db: AsyncSession, ctx: StudioContext, package_id: uuid.UUID) -> StudioPackage:
    found = await db.scalar(
        select(StudioPackage).where(StudioPackage.id == package_id, StudioPackage.studio_id == ctx.studio_id)
    )
    if found is None:
        raise NotFoundError("Package not found.")
    return found


async def save_package(
    db: AsyncSession, ctx: StudioContext, data: schemas.PackageIn, package_id: uuid.UUID | None = None
) -> schemas.PackageOut:
    ctx.require(Capability.STUDIO_MANAGE)
    same_name = select(StudioPackage.id).where(
        StudioPackage.studio_id == ctx.studio_id,
        func.lower(StudioPackage.name) == data.name.lower(),
        StudioPackage.archived.is_(False),
    )
    if package_id is not None:
        same_name = same_name.where(StudioPackage.id != package_id)
    clash = await db.scalar(same_name)
    if clash:
        raise ConflictError("You already have a package with this name.", code="package_exists")
    values = data.model_dump(mode="json")
    if package_id is None:
        count = await db.scalar(select(func.count()).where(StudioPackage.studio_id == ctx.studio_id))
        package = StudioPackage(studio_id=ctx.studio_id, position=int(count or 0), **values)
        db.add(package)
        await db.flush()
    else:
        package = await get_package(db, ctx, package_id)
        for field, value in values.items():
            setattr(package, field, value)
    audit.record(
        db,
        "package.saved",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="studio_package",
        entity_id=package.id,
    )
    await db.commit()
    return to_out(ctx, package)


async def archive_package(db: AsyncSession, ctx: StudioContext, package_id: uuid.UUID) -> None:
    """Removed from the list; bookings that used it keep its name."""
    ctx.require(Capability.STUDIO_MANAGE)
    package = await get_package(db, ctx, package_id)
    package.archived = True
    package.name = f"{package.name} (removed {uuid.uuid4().hex[:4]})"[:120]
    audit.record(
        db,
        "package.removed",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="studio_package",
        entity_id=package.id,
    )
    await db.commit()


# Examples a new studio starts with, so its first quotation takes a minute. Prices are left at
# zero on purpose: the studio sets its own (we never suggest what a studio should charge).
STARTER_PACKAGES: list[dict[str, object]] = [
    {
        "name": "Wedding: full coverage",
        "description": "Example package. Edit what's included and set your price.",
        "services": [
            {"count": 1, "name": "Traditional photographer"},
            {"count": 1, "name": "Candid photographer"},
            {"count": 1, "name": "Traditional videographer"},
        ],
        "deliverables": [
            {"count": 1, "name": "Online gallery with face search for guests"},
            {"count": 1, "name": "Edited photos (all functions)"},
            {"count": 1, "name": "Highlight film"},
            {"count": 1, "name": "Printed album (40 sheets)"},
        ],
        "complimentary": [{"count": 1, "name": "Pre-wedding consultation"}],
    },
    {
        "name": "Wedding: photos only",
        "description": "Example package. Edit what's included and set your price.",
        "services": [{"count": 1, "name": "Candid photographer"}],
        "deliverables": [
            {"count": 1, "name": "Online gallery with face search for guests"},
            {"count": 1, "name": "Edited photos (all functions)"},
        ],
    },
    {
        "name": "Pre-wedding shoot",
        "description": "Example package. Edit what's included and set your price.",
        "services": [{"count": 1, "name": "Photographer"}],
        "deliverables": [{"count": 1, "name": "Edited photos"}],
    },
]


def add_starter_packages(db: AsyncSession, studio_id: uuid.UUID) -> None:
    """Adds the example packages in the caller's transaction (a brand-new studio only)."""
    for position, package in enumerate(STARTER_PACKAGES):
        db.add(StudioPackage(studio_id=studio_id, position=position, price_paise=0, **package))
