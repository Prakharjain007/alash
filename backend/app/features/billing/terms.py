"""Terms library: named pieces of terms and conditions a studio reuses across quotations.

A quotation picks snippets and orders them (`QuoteContent.terms_snippet_ids`); with none picked it
prints the letterhead's terms. Either way the text is copied into the version when it is sent, so
editing or deleting a snippet later never changes a sent quotation.
"""

import uuid
from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError, UnprocessableError
from app.features.audit import service as audit
from app.features.billing import schemas
from app.features.billing import service as billing
from app.features.billing.models import TermsSnippet
from app.features.studios.dependencies import StudioContext

MAX_SNIPPETS = 50
TERMS_MAX_CHARS = 6000  # QuoteContent.terms


def _out(s: TermsSnippet) -> schemas.TermsSnippetOut:
    return schemas.TermsSnippetOut(id=s.id, title=s.title, body=s.body, position=s.position)


async def _rows(db: AsyncSession, studio_id: uuid.UUID) -> list[TermsSnippet]:
    return list(
        await db.scalars(
            select(TermsSnippet)
            .where(TermsSnippet.studio_id == studio_id)
            .order_by(TermsSnippet.position, TermsSnippet.created_at)
        )
    )


async def _get(db: AsyncSession, ctx: StudioContext, snippet_id: uuid.UUID) -> TermsSnippet:
    row = await db.scalar(
        select(TermsSnippet).where(TermsSnippet.id == snippet_id, TermsSnippet.studio_id == ctx.studio_id)
    )
    if row is None:
        raise NotFoundError("Terms not found.")
    return row


def _audit(db: AsyncSession, ctx: StudioContext, action: str, entity_id: uuid.UUID | None) -> None:
    audit.record(
        db,
        action,
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="terms_snippet",
        entity_id=entity_id,
    )


async def list_snippets(db: AsyncSession, ctx: StudioContext) -> list[schemas.TermsSnippetOut]:
    billing.require_read(ctx)
    return [_out(s) for s in await _rows(db, ctx.studio_id)]


async def create_snippet(
    db: AsyncSession, ctx: StudioContext, data: schemas.TermsSnippetIn
) -> schemas.TermsSnippetOut:
    billing.require_manage(ctx)
    count, last = (
        await db.execute(
            select(func.count(), func.max(TermsSnippet.position)).where(
                TermsSnippet.studio_id == ctx.studio_id
            )
        )
    ).one()
    if count >= MAX_SNIPPETS:
        raise UnprocessableError(
            f"The terms library holds up to {MAX_SNIPPETS} entries. Delete one to add another.",
            code="terms_limit",
        )
    row = TermsSnippet(
        studio_id=ctx.studio_id, title=data.title, body=data.body, position=(last or 0) + 1 if count else 0
    )
    db.add(row)
    await db.flush()
    _audit(db, ctx, "billing.terms_created", row.id)
    await db.commit()
    await db.refresh(row)
    return _out(row)


async def update_snippet(
    db: AsyncSession, ctx: StudioContext, snippet_id: uuid.UUID, data: schemas.TermsSnippetIn
) -> schemas.TermsSnippetOut:
    billing.require_manage(ctx)
    row = await _get(db, ctx, snippet_id)
    row.title, row.body = data.title, data.body
    _audit(db, ctx, "billing.terms_updated", row.id)
    await db.commit()
    await db.refresh(row)
    return _out(row)


async def delete_snippet(db: AsyncSession, ctx: StudioContext, snippet_id: uuid.UUID) -> None:
    """Sent quotations keep their copied text; drafts that picked it simply stop printing it."""
    billing.require_manage(ctx)
    row = await _get(db, ctx, snippet_id)
    await db.delete(row)
    _audit(db, ctx, "billing.terms_deleted", snippet_id)
    await db.commit()


async def reorder(
    db: AsyncSession, ctx: StudioContext, data: schemas.TermsOrderIn
) -> list[schemas.TermsSnippetOut]:
    billing.require_manage(ctx)
    rows = await _rows(db, ctx.studio_id)
    if len(set(data.ids)) != len(data.ids) or set(data.ids) != {r.id for r in rows}:
        raise UnprocessableError(
            "The list changed in the meantime. Reload and try again.", code="terms_order_mismatch"
        )
    by_id = {r.id: r for r in rows}
    for position, snippet_id in enumerate(data.ids):
        by_id[snippet_id].position = position
    _audit(db, ctx, "billing.terms_reordered", None)
    await db.commit()
    return [_out(s) for s in await _rows(db, ctx.studio_id)]


async def check_picked(db: AsyncSession, studio_id: uuid.UUID, ids: Sequence[uuid.UUID] | None) -> None:
    """A quotation may only pick this studio's snippets (each once)."""
    if not ids:
        return
    found = set(
        await db.scalars(
            select(TermsSnippet.id).where(TermsSnippet.studio_id == studio_id, TermsSnippet.id.in_(ids))
        )
    )
    if len(set(ids)) != len(ids) or found != set(ids):
        raise UnprocessableError("Choose terms from your terms library.", code="invalid_terms")


async def picked_text(db: AsyncSession, studio_id: uuid.UUID, ids: Sequence[uuid.UUID]) -> str | None:
    """The chosen snippets' text in the chosen order (snippets deleted since are skipped)."""
    if not ids:
        return None
    rows = {
        r.id: r
        for r in await db.scalars(
            select(TermsSnippet).where(TermsSnippet.studio_id == studio_id, TermsSnippet.id.in_(ids))
        )
    }
    text = "\n".join(rows[i].body for i in ids if i in rows).strip()
    return text[:TERMS_MAX_CHARS] or None
