"""Client-paid gallery renewal: before a gallery closes, the family can keep it open longer by paying
the studio's renewal price. They pay the studio directly (UPI link for the exact amount, or however
they usually pay) and tell the studio with the reference; the studio confirms, the closing date moves
and the payment is recorded. No money passes through Studio Slate.
"""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal

from fastapi import Request
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import ForeignKey, String, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.core import rate_limit
from app.core.errors import ConflictError, ForbiddenError, NotFoundError, UnprocessableError
from app.core.permissions import Capability
from app.database.base import Base, UUIDPrimaryKey
from app.features.audit import service as audit
from app.features.gallery.models import Gallery
from app.features.studios.dependencies import StudioContext

OFFER_WINDOW = timedelta(days=45)  # the family sees the offer this long before closing

Status = Literal["requested", "confirmed", "declined"]


class GalleryRenewal(UUIDPrimaryKey, Base):
    __tablename__ = "gallery_renewals"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"))
    gallery_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("galleries.id", ondelete="CASCADE"), index=True)
    amount_paise: Mapped[int]
    days: Mapped[int]
    payer_name: Mapped[str] = mapped_column(String(120))
    reference: Mapped[str | None] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(12), default="requested")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    decided_at: Mapped[datetime | None]
    decided_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    new_expires_at: Mapped[datetime | None]


class RenewalOffer(BaseModel):
    offered: bool
    price_paise: int | None = None
    days: int | None = None
    closes_at: datetime | None = None
    studio_name: str | None = None
    upi_uri: str | None = Field(
        default=None, description="upi://pay link for exactly this amount, when set up"
    )
    pending: bool = False
    last_status: Status | None = None


class RenewalIn(BaseModel):
    payer_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    reference: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] | None = Field(
        default=None, description="UPI transaction ID (UTR) or how they paid"
    )


class RenewalOut(BaseModel):
    id: uuid.UUID
    amount_paise: int
    days: int
    payer_name: str
    reference: str | None
    status: Status
    created_at: datetime
    decided_at: datetime | None
    new_expires_at: datetime | None


def _now() -> datetime:
    return datetime.now(UTC)


def _out(r: GalleryRenewal) -> RenewalOut:
    return RenewalOut(
        id=r.id,
        amount_paise=r.amount_paise,
        days=r.days,
        payer_name=r.payer_name,
        reference=r.reference,
        status=r.status,
        created_at=r.created_at,
        decided_at=r.decided_at,
        new_expires_at=r.new_expires_at,
    )


async def _family_access(db: AsyncSession, code: str, request: Request):  # type: ignore[no-untyped-def]
    from app.features.gallery import public

    access = await public.load(db, code, request)
    public._require_access(access)
    if access.selector is None:
        raise ForbiddenError("Only the family's gallery links can renew the gallery.", code="view_only")
    return access


async def offer(db: AsyncSession, code: str, request: Request) -> RenewalOffer:
    from app.features.billing import upi
    from app.features.billing.models import BusinessProfile
    from app.features.gallery.service import defaults_of

    access = await _family_access(db, code, request)
    g, studio = access.gallery, access.studio
    d = defaults_of(studio.gallery_defaults)
    latest = await db.scalar(
        select(GalleryRenewal)
        .where(GalleryRenewal.gallery_id == g.id)
        .order_by(GalleryRenewal.created_at.desc())
    )
    pending = latest is not None and latest.status == "requested"
    if not d.renewal_price_paise or g.expires_at - _now() > OFFER_WINDOW:
        return RenewalOffer(offered=False, pending=pending, last_status=latest.status if latest else None)
    profile = await db.scalar(
        select(BusinessProfile)
        .where(BusinessProfile.studio_id == studio.id)
        .order_by(BusinessProfile.is_default.desc())
        .limit(1)
    )
    uri = (
        upi.pay_uri(profile.upi_id, profile.name, d.renewal_price_paise, f"Gallery {g.album_id}")
        if profile is not None and profile.upi_id and studio.country == "IN"
        else None
    )
    return RenewalOffer(
        offered=True,
        price_paise=d.renewal_price_paise,
        days=d.renewal_days,
        closes_at=g.expires_at,
        studio_name=studio.name,
        upi_uri=uri,
        pending=pending,
        last_status=latest.status if latest else None,
    )


async def request_renewal(db: AsyncSession, code: str, request: Request, data: RenewalIn) -> RenewalOffer:
    """The family says they've paid; the studio checks and confirms."""
    from app.features.notifications.service import notify

    access = await _family_access(db, code, request)
    current = await offer(db, code, request)
    if not current.offered or current.price_paise is None or current.days is None:
        raise ConflictError("This gallery can't be renewed right now.", code="renewal_not_offered")
    if current.pending:
        raise ConflictError("Your renewal is already with the studio.", code="renewal_pending")
    await rate_limit.hit(f"gallery-renewal:{access.gallery.id}", limit=5, window_seconds=86_400)
    db.add(
        GalleryRenewal(
            studio_id=access.studio.id,
            gallery_id=access.gallery.id,
            amount_paise=current.price_paise,
            days=current.days,
            payer_name=data.payer_name,
            reference=data.reference or None,
        )
    )
    notify(
        db,
        access.studio.id,
        "gallery_renewal",
        f"{data.payer_name} paid to keep {access.gallery.title} open",
        f"Check the payment ({data.reference or 'no reference given'}), then confirm the renewal.",
        f"/bookings/{access.gallery.order_id}?tab=gallery",
    )
    await db.commit()
    return await offer(db, code, request)


async def _gallery_for(db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID) -> Gallery:
    from app.features.gallery.service import get_or_create

    return await get_or_create(db, ctx, order_id)


async def list_renewals(db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID) -> list[RenewalOut]:
    gallery = await _gallery_for(db, ctx, order_id)
    rows = await db.scalars(
        select(GalleryRenewal)
        .where(GalleryRenewal.gallery_id == gallery.id)
        .order_by(GalleryRenewal.created_at.desc())
    )
    return [_out(r) for r in rows]


async def decide(
    db: AsyncSession, ctx: StudioContext, renewal_id: uuid.UUID, confirm: bool
) -> list[RenewalOut]:
    """Confirm: the closing date moves by the renewal's days (from today if already past) and, for
    people who handle money, the payment is recorded against the booking. Decline: nothing changes."""
    from app.features.subscriptions import service as plans

    ctx.require(Capability.MEDIA_MANAGE)
    renewal = await db.scalar(
        select(GalleryRenewal).where(
            GalleryRenewal.id == renewal_id, GalleryRenewal.studio_id == ctx.studio_id
        )
    )
    if renewal is None:
        raise NotFoundError("Renewal not found.")
    if renewal.status != "requested":
        raise ConflictError("This renewal was already handled.", code="renewal_decided")
    gallery = await db.get_one(Gallery, renewal.gallery_id)
    renewal.decided_at = _now()
    renewal.decided_by = ctx.user.id
    if confirm and not gallery.published:
        raise ConflictError(
            "This gallery has already closed and its web copies are gone. Decline and share it again.",
            code="gallery_closed",
        )
    if confirm:
        new_expiry = max(gallery.expires_at, _now()) + timedelta(days=renewal.days)
        limit = await plans.gallery_expiry_limit(db, ctx.studio)
        if new_expiry > limit + timedelta(days=1):
            raise UnprocessableError(
                f"Your plan keeps galleries open until {limit:%d %b %Y}. Upgrade the plan to renew this far.",
                code="plan_limit",
            )
        gallery.expires_at = new_expiry
        gallery.expiry_warned = None
        renewal.status = "confirmed"
        renewal.new_expires_at = new_expiry
        if ctx.can(Capability.BILLING_MANAGE):
            from app.features.billing import schemas as billing_schemas
            from app.features.billing import service as billing
            from app.features.billing.models import PaymentMethod

            await billing.record_payment(
                db,
                ctx,
                billing_schemas.PaymentIn(
                    order_id=gallery.order_id,
                    amount_paise=renewal.amount_paise,
                    method=PaymentMethod.UPI if renewal.reference else PaymentMethod.OTHER,
                    paid_on=_now().date(),
                    reference=renewal.reference,
                    notes=f"Gallery renewal, {renewal.days} days",
                ),
                commit=False,
            )
    else:
        renewal.status = "declined"
    audit.record(
        db,
        f"gallery.renewal_{renewal.status}",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="order",
        entity_id=gallery.order_id,
    )
    await db.commit()
    return await list_renewals(db, ctx, gallery.order_id)
