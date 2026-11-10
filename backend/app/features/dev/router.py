"""Development and test helpers. Mounted only when `settings.dev_tools_enabled` (console email in
development/test); never in staging or production."""

from datetime import datetime

from fastapi import APIRouter
from pydantic import BaseModel

from app.integrations.messaging import OUTBOX

router = APIRouter(prefix="/dev", tags=["dev"], include_in_schema=False)


class OutboxItem(BaseModel):
    channel: str
    to: str
    subject: str
    body: str
    sent_at: datetime


@router.get("/outbox", response_model=list[OutboxItem])
async def outbox() -> list[OutboxItem]:
    """Messages the console email/SMS senders would have delivered, newest first."""
    return [OutboxItem(**vars(m)) for m in reversed(OUTBOX)]
