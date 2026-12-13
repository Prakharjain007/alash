"""Two small per-member settings upserted independently of access revisions."""

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.features.assistant.models import AssistantPreference
from app.features.assistant.schemas import AssistantPreferences
from app.features.studios.dependencies import StudioContext


async def get(db: AsyncSession, ctx: StudioContext) -> AssistantPreferences:
    row = await db.get(AssistantPreference, ctx.membership.id)
    return AssistantPreferences.model_validate(row) if row else AssistantPreferences()


async def save(
    db: AsyncSession, ctx: StudioContext, preferences: AssistantPreferences
) -> AssistantPreferences:
    fields = preferences.model_dump()
    statement = insert(AssistantPreference).values(membership_id=ctx.membership.id, **fields)
    await db.execute(statement.on_conflict_do_update(index_elements=["membership_id"], set_=fields))
    await db.commit()
    return preferences
