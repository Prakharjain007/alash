"""Small deterministic answers for common handbook and analytics questions."""

import re
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.region import format_money
from app.features.assistant.schemas import ChartPoint, ChatChart, ChatLink, ChatResponse
from app.features.auth.models import AuthSession
from app.features.billing import service as billing
from app.features.billing.models import Payment
from app.features.clients.service import studio_today
from app.features.studios.dependencies import StudioContext

RECEIPTS = re.compile(
    r"(?:compare|show)(?: me)?(?: our)? (?:monthly )?(?:payments received|cash received|revenue)"
    r" (?:across|over|for) (?:the )?(?:last )?(?:six|6) months"
)


async def answer_insight(
    db: AsyncSession, ctx: StudioContext, session: AuthSession, message: str
) -> ChatResponse | None:
    normalized = " ".join(message.casefold().rstrip(".?!").split())
    if not RECEIPTS.fullmatch(normalized):
        return None

    billing.require_read(ctx)
    await billing.ensure_unlocked(db, ctx, session)
    today = studio_today(ctx)
    current_month = today.year * 12 + today.month - 1
    months = [date(index // 12, index % 12 + 1, 1) for index in range(current_month - 5, current_month + 1)]
    month = func.to_char(Payment.paid_on, "YYYY-MM")
    totals: dict[str, int] = dict(
        (
            await db.execute(
                select(month, func.sum(Payment.amount_paise))
                .where(
                    Payment.studio_id == ctx.studio_id,
                    Payment.voided_at.is_(None),
                    Payment.paid_on.between(months[0], today),
                )
                .group_by(month)
            )
        ).all()
    )
    amounts = [totals.get(first.strftime("%Y-%m"), 0) for first in months]
    result = ChatResponse(
        answer=(
            f"Recorded payments total **{format_money(sum(amounts), ctx.studio.country)}** across "
            f"the six calendar months through {today.isoformat()}. The current month is partial."
        ),
        links=[ChatLink(label="Billing reports", url="/billing/reports")],
        chart=ChatChart(
            title="Payments received by month",
            points=[
                ChartPoint(
                    label=first.strftime("%b %Y"),
                    value=amount,
                    display=format_money(amount, ctx.studio.country),
                )
                for first, amount in zip(months, amounts, strict=True)
            ],
        ),
    )
    result._keep_in_history = False
    return result
