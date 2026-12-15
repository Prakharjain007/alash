"""Family reviews (M3, 2026-12-11): once photos are delivered, the booking's tracking link asks the
family for a short review. It reaches the studio as pending; approving copies it onto the public
studio page, hiding keeps it off. The Google review link stays optional and is never a gate.

The family can change its review until the studio has decided on it.
"""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError
from app.core.permissions import Capability
from app.features.audit import service as audit
from app.features.billing.schemas import TrackReview
from app.features.bookings.deliverables import Deliverable
from app.features.bookings.models import Order, OrderStatus
from app.features.notifications.service import notify
from app.features.profile.models import FamilyReview, StudioProfile
from app.features.studios.dependencies import StudioContext
from app.features.studios.models import Studio

MAX_PAGE_REVIEWS = 12  # what the studio page shows (StudioPageIn.reviews)


class FamilyReviewIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80)]
    rating: Annotated[int, Field(ge=1, le=5)]
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=600)]


class FamilyReviewOut(BaseModel):
    order_id: uuid.UUID
    order_title: str
    name: str
    rating: int
    text: str | None
    status: Literal["pending", "approved", "hidden"]
    updated_at: datetime


async def delivered(db: AsyncSession, order: Order) -> bool:
    """Photos delivered: the booking is completed or a deliverable the family sees is delivered."""
    if order.status == OrderStatus.COMPLETED:
        return True
    return bool(
        await db.scalar(
            select(Deliverable.id)
            .where(
                Deliverable.order_id == order.id,
                Deliverable.client_visible.is_(True),
                Deliverable.status == "delivered",
            )
            .limit(1)
        )
    )


async def for_order(db: AsyncSession, order_id: uuid.UUID) -> TrackReview | None:
    r = await db.get(FamilyReview, order_id)
    if r is None:
        return None
    return TrackReview(name=r.name, rating=r.rating, text=r.text, status=r.status)


async def submit(db: AsyncSession, order: Order, data: FamilyReviewIn) -> None:
    """Public (tracking link): leave or change the family's review. Called with the link checked."""
    if not await delivered(db, order):
        raise ConflictError("Reviews open once your photos are delivered.", code="not_delivered")
    review = await db.get(FamilyReview, order.id, with_for_update=True)
    if review is not None and review.status != "pending":
        raise ConflictError("The studio has already seen your review. Thank you!", code="review_closed")
    is_new = review is None
    if review is None:
        review = FamilyReview(order_id=order.id, studio_id=order.studio_id)
        db.add(review)
    review.name, review.rating, review.text = data.name, data.rating, data.text
    if is_new:
        notify(
            db,
            order.studio_id,
            "family_review",
            f"{data.name} left a {data.rating}-star review"[:160],
            f"{order.title}. Approve it to show it on your studio website.",
            "/settings/page#reviews",
        )
    await db.commit()


def _out(r: FamilyReview, title: str) -> FamilyReviewOut:
    return FamilyReviewOut(
        order_id=r.order_id,
        order_title=title,
        name=r.name,
        rating=r.rating,
        text=r.text,
        status=r.status,
        updated_at=r.updated_at,
    )


async def list_reviews(db: AsyncSession, ctx: StudioContext) -> list[FamilyReviewOut]:
    ctx.require(Capability.STUDIO_MANAGE)
    rows = await db.execute(
        select(FamilyReview, Order.title)
        .join(Order, Order.id == FamilyReview.order_id)
        .where(FamilyReview.studio_id == ctx.studio_id)
        .order_by(FamilyReview.status != "pending", FamilyReview.updated_at.desc())
        .limit(100)
    )
    return [_out(r, title) for r, title in rows]


async def decide(
    db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID, action: Literal["approve", "hide"]
) -> FamilyReviewOut:
    """Approve copies the review onto the studio page (newest first); hide keeps it off. Either way
    the family can no longer change it. Taking a shown review off is done in the page's own list."""
    ctx.require(Capability.STUDIO_MANAGE)
    review = await db.scalar(
        select(FamilyReview)
        .where(FamilyReview.order_id == order_id, FamilyReview.studio_id == ctx.studio_id)
        .with_for_update()
    )
    if review is None:
        raise NotFoundError("Review not found.")
    order = await db.get_one(Order, order_id)
    if action == "approve" and review.status != "approved":
        from app.features.profile.service import _ensure

        profile: StudioProfile = await _ensure(db, await db.get_one(Studio, ctx.studio_id))
        if len(profile.reviews) >= MAX_PAGE_REVIEWS:
            raise ConflictError(
                f"Your studio website shows at most {MAX_PAGE_REVIEWS} reviews. Remove one there first.",
                code="page_reviews_full",
            )
        entry: dict[str, object] = {
            "name": review.name,
            "event": order.title[:80],
            "text": review.text,
            "rating": review.rating,
        }
        profile.reviews = [entry, *profile.reviews]
        review.status = "approved"
    elif action == "hide":
        review.status = "hidden"
    audit.record(
        db,
        f"family_review.{action}",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="order",
        entity_id=order_id,
    )
    await db.commit()
    await db.refresh(review)  # updated_at expired on commit
    return _out(review, order.title)
