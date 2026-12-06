from typing import Annotated

from fastapi import APIRouter, Query

from app.features.assistant.schemas import ChatInput
from app.features.auth.dependencies import CurrentSession, DbSession
from app.features.search import answers, guard, service
from app.features.search.schemas import SearchAnswer, SearchResults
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


@router.post("/search/answer", response_model=SearchAnswer)
async def answer(
    body: ChatInput, studio: CurrentStudio, db: DbSession, session: CurrentSession
) -> SearchAnswer:
    if not guard.allows_question(body.message):
        return SearchAnswer(answer=guard.REFUSAL)
    return await answers.answer_question(
        body, studio, db, show_billing=service.billing_visible(studio, session.session.billing_unlocked_until)
    )
