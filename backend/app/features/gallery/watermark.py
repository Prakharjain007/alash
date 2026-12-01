"""The studio's watermark style: text or logo, where it sits, how big and how strong.

Saved on the studio and turned into the compact spec the signed image links carry (see images.py),
so the image server draws it on the fly; no watermarked copies are stored (CLAUDE.md storage rules).
"""

import json

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import Capability
from app.features.audit import service as audit
from app.features.gallery import schemas
from app.features.studios.dependencies import StudioContext
from app.features.studios.models import Studio
from app.integrations.storage import get_storage


def style_of(stored: dict[str, object] | None) -> schemas.WatermarkStyle:
    """The saved style; anything missing or no longer valid falls back to the built-in default."""
    try:
        return schemas.WatermarkStyle.model_validate(stored or {})
    except ValueError:
        return schemas.WatermarkStyle()


def spec_for(studio: Studio) -> str:
    """The watermark spec for this studio's images (text falls back to the studio name)."""
    style = style_of(studio.watermark_style)
    spec: dict[str, object] = {"p": style.position, "z": style.size, "o": style.opacity, "m": style.margin}
    if style.mode == "logo" and studio.logo_key:
        spec["l"] = studio.logo_key
    else:
        spec["t"] = (style.text or studio.name)[:40]
    return json.dumps(spec, separators=(",", ":"))


def _out(studio: Studio) -> schemas.WatermarkOut:
    logo_url = get_storage().presign_download(studio.logo_key, 3600) if studio.logo_key else None
    return schemas.WatermarkOut(
        style=style_of(studio.watermark_style), studio_name=studio.name, logo_url=logo_url
    )


async def get(ctx: StudioContext) -> schemas.WatermarkOut:
    ctx.require(Capability.MEDIA_MANAGE)
    return _out(ctx.studio)


async def save(db: AsyncSession, ctx: StudioContext, style: schemas.WatermarkStyle) -> schemas.WatermarkOut:
    ctx.require(Capability.STUDIO_MANAGE)
    ctx.studio.watermark_style = style.model_dump(mode="json")
    audit.record(
        db,
        "studio.watermark_updated",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="studio",
        entity_id=ctx.studio_id,
    )
    await db.commit()
    return _out(ctx.studio)
