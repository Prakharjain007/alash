import uuid
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

LayerKind = Literal["payments", "tasks", "selection", "expiry"]


class CalendarItem(BaseModel):
    """Something due on a day, shown on the calendar beside the functions."""

    kind: LayerKind
    day: date = Field(description="The day in the studio's time zone")
    title: str
    subtitle: str | None = None
    order_id: uuid.UUID | None = None
    client_id: uuid.UUID | None = None
    invoice_id: uuid.UUID | None = None
    task_id: uuid.UUID | None = None
    amount_paise: int | None = Field(default=None, description="Balance still due (payments only)")
    overdue: bool = False


class CalendarLayers(BaseModel):
    kinds: list[LayerKind] = Field(description="Layers this member may see")
    items: list[CalendarItem]
