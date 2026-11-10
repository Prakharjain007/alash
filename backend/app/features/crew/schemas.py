import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from app.features.auth.schemas import Phone

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
CrewRole = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
Paise = Annotated[int, Field(ge=0, le=10_000_000_00)]


class CrewCreate(BaseModel):
    name: Name
    role: CrewRole
    phone: Phone | None = None
    daily_rate_paise: Paise | None = None
    notes: Annotated[str, StringConstraints(max_length=2000)] | None = None


class CrewUpdate(BaseModel):
    name: Name | None = None
    role: CrewRole | None = None
    phone: Phone | None = None
    daily_rate_paise: Paise | None = None
    notes: Annotated[str, StringConstraints(max_length=2000)] | None = None
    is_active: bool | None = None


class CrewOut(BaseModel):
    id: uuid.UUID
    name: str
    role: str
    phone: str | None
    daily_rate_paise: int | None = Field(description="Null when the caller can't see finances")
    notes: str | None
    is_active: bool
    created_at: datetime
