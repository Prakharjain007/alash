"""Fill with AI: turns a screenshot or pasted text into a draft for the studio to check."""

from fastapi import APIRouter

from app.features.ai_entry import service
from app.features.studios.dependencies import CurrentStudio

router = APIRouter(prefix="/ai", tags=["ai entry"])


@router.post("/extract", response_model=service.Extraction)
async def extract(body: service.ExtractIn, studio: CurrentStudio) -> service.Extraction:
    """A draft client, expense, payment or price list from a screenshot or text. Nothing is saved."""
    return await service.extract(studio, body)
