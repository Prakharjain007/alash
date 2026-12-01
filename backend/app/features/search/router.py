from typing import Annotated

from fastapi import APIRouter, Query

from app.features.auth.dependencies import CurrentSession, DbSession
from app.features.search import service
from app.features.search.schemas import SearchResults
from app.features.studios.dependencies import CurrentStudio

router = APIRouter(tags=["search"])


@router.get("/search", response_model=SearchResults)
async def search(
    studio: CurrentStudio,
    session: CurrentSession,
    db: DbSession,
    q: Annotated[str, Query(min_length=1, max_length=100, description="Name, phone or number")],
) -> SearchResults:
    return await service.search(
        db, studio, q, show_billing=service.billing_visible(studio, session.session.billing_unlocked_until)
    )
