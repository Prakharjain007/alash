import uuid
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from app.features.billing.schemas import QuoteAddOn, QuoteDeliverable, QuoteService

Money = Annotated[int, Field(ge=0, le=100_000_000_00)]


class PackageIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    price_paise: Money = 0
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] | None = None
    services: Annotated[list[QuoteService], Field(max_length=30)] = Field(
        default_factory=list, description="What's included at every function"
    )
    deliverables: Annotated[list[QuoteDeliverable], Field(max_length=40)] = Field(default_factory=list)
    complimentary: Annotated[list[QuoteDeliverable], Field(max_length=20)] = Field(default_factory=list)
    add_ons: Annotated[list[QuoteAddOn], Field(max_length=40)] = Field(
        default_factory=list, description="Offered as optional add-ons on the quotation"
    )


class PackageOut(BaseModel):
    id: uuid.UUID
    name: str
    price_paise: int | None = Field(description="Null when the caller can't see finances")
    description: str | None
    services: list[QuoteService]
    deliverables: list[QuoteDeliverable]
    complimentary: list[QuoteDeliverable]
    add_ons: list[QuoteAddOn]
