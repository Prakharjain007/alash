from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from app.features.auth.dependencies import CurrentSession, DbSession
from app.features.calendar import service
from app.features.calendar.schemas import CalendarLayers, LayerKind
from app.features.search.service import billing_visible
from app.features.studios.dependencies import CurrentStudio

router = APIRouter(tags=["calendar"])


@router.get("/calendar/layers", response_model=CalendarLayers)
async def calendar_layers(
    studio: CurrentStudio,
    session: CurrentSession,
    db: DbSession,
    start: date,
    end: date,
    kinds: Annotated[
        list[LayerKind] | None, Query(description="Layers to load; all allowed ones when empty")
    ] = None,
) -> CalendarLayers:
    return await service.layers(
        db,
        studio,
        start,
        end,
        kinds,
        show_billing=billing_visible(studio, session.session.billing_unlocked_until),
    )
