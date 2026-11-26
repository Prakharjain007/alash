"""How much a gallery's photos are loved, and the "best first" order built on it.

Love score per photo, from what the family and guests already do (nothing new is tracked):
- Important +3, Selected +2, Remove -2 per selector; a comment +1
- each download +2

Two orders, for two jobs:
- Folder pages use `sharp_first`: sharpness only. It never changes once a photo is processed, so
  paging through a folder stays stable while the family picks (a live score would move photos
  between pages and show some twice, others never).
- The highlights strip uses `best_first`: love score + 3 x sharpness. It is fetched once per visit,
  so it may follow what the family loves.
Photos processed before sharpness existed count as 0.5, neither pushed down nor up.
"""

import uuid

from sqlalchemy import Float, Select, cast, func, literal, select, union_all
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement
from sqlalchemy.sql.selectable import Subquery

from app.features.gallery.models import GalleryView, Mark, Pick, Selector
from app.features.media.models import Photo

SHARPNESS_WEIGHT = 3.0
UNKNOWN_SHARPNESS = 0.5


def love_scores(gallery_id: uuid.UUID) -> Subquery:
    """(photo_id, score, important, selected, removed, comments, downloads) for photos with any activity."""
    picks = (
        select(
            Pick.photo_id.label("photo_id"),
            func.count().filter(Pick.mark == Mark.IMPORTANT).label("important"),
            func.count().filter(Pick.mark == Mark.SELECTED).label("selected"),
            func.count().filter(Pick.mark == Mark.REMOVED).label("removed"),
            func.count(Pick.comment).label("comments"),
            literal(0).label("downloads"),
        )
        .join(Selector, Selector.id == Pick.selector_id)
        .where(Selector.gallery_id == gallery_id)
        .group_by(Pick.photo_id)
    )
    downloads = (
        select(
            GalleryView.photo_id.label("photo_id"),
            literal(0).label("important"),
            literal(0).label("selected"),
            literal(0).label("removed"),
            literal(0).label("comments"),
            func.sum(GalleryView.count).label("downloads"),
        )
        .where(
            GalleryView.gallery_id == gallery_id,
            GalleryView.kind == "download",
            GalleryView.photo_id.is_not(None),
        )
        .group_by(GalleryView.photo_id)
    )
    both = union_all(picks, downloads).subquery()
    important = func.sum(both.c.important)
    selected = func.sum(both.c.selected)
    removed = func.sum(both.c.removed)
    comments = func.sum(both.c.comments)
    dl = func.sum(both.c.downloads)
    return (
        select(
            both.c.photo_id,
            (important * 3 + selected * 2 - removed * 2 + comments + dl * 2).label("score"),
            important.label("important"),
            selected.label("selected"),
            removed.label("removed"),
            comments.label("comments"),
            dl.label("downloads"),
        )
        .group_by(both.c.photo_id)
        .subquery("love")
    )


def best_first(query: Select[Photo], gallery_id: uuid.UUID) -> Select[Photo]:
    """Adds the best-first order to a query over Photo (keeps its filters)."""
    love = love_scores(gallery_id)
    rank: ColumnElement[float] = cast(
        func.coalesce(love.c.score, 0), Float
    ) + SHARPNESS_WEIGHT * func.coalesce(Photo.sharpness, UNKNOWN_SHARPNESS)
    return query.outerjoin(love, love.c.photo_id == Photo.id).order_by(
        rank.desc(), Photo.position, Photo.created_at
    )


def sharp_first(query: Select[Photo]) -> Select[Photo]:
    """Sharper photos first, then upload order. Stable for paging (see the module note)."""
    return query.order_by(
        func.coalesce(Photo.sharpness, UNKNOWN_SHARPNESS).desc(), Photo.position, Photo.created_at
    )


async def most_loved(db: AsyncSession, gallery_id: uuid.UUID, limit: int = 10) -> list[dict[str, object]]:
    """The photos with the highest love score (positive only), for event insights."""
    love = love_scores(gallery_id)
    rows = await db.execute(
        select(Photo.id, Photo.original_filename, love)
        .join(love, love.c.photo_id == Photo.id)
        .where(love.c.score > 0)
        .order_by(love.c.score.desc(), Photo.position)
        .limit(limit)
    )
    return [
        {
            "photo_id": r.id,
            "filename": r.original_filename,
            "score": int(r.score),
            "important": int(r.important),
            "selected": int(r.selected),
            "comments": int(r.comments),
            "downloads": int(r.downloads),
        }
        for r in rows
    ]
