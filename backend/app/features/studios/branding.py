"""Whether a studio's client pages may leave out Studio Slate.

White label is a paid-plan feature: free plans and trials always carry the "Powered by Studio Slate"
credit, whatever the studio's switch says, so the setting can be prepared during a trial and takes
effect once a paid plan that includes it is active.
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.features.studios.models import Studio


async def hides_slate(db: AsyncSession, studio: Studio) -> bool:
    if not studio.white_label:
        return False
    from app.features.subscriptions.models import Plan, Subscription

    row = (
        await db.execute(
            select(Plan.white_label, Plan.price_paise, Subscription.status)
            .join(Subscription, Subscription.plan_id == Plan.id)
            .where(Subscription.studio_id == studio.id)
            .order_by(Subscription.created_at.desc())
            .limit(1)
        )
    ).first()
    return bool(row and row.white_label and row.status == "active" and (row.price_paise or 0) > 0)
