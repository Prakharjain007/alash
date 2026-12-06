import uuid

from pydantic import BaseModel, Field


class SearchHit(BaseModel):
    id: uuid.UUID
    title: str
    subtitle: str | None = None
    order_id: uuid.UUID | None = None
    client_id: uuid.UUID | None = None


class SearchResults(BaseModel):
    """Up to a few matches of each kind. A kind the member may not see comes back empty."""

    clients: list[SearchHit]
    bookings: list[SearchHit]
    invoices: list[SearchHit]
    quotations: list[SearchHit]
    galleries: list[SearchHit]


class SearchSource(BaseModel):
    title: str
    href: str


class SearchAnswer(BaseModel):
    answer: str
    sources: list[SearchSource] = Field(default_factory=list)
