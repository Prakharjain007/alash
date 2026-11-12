import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, StringConstraints

from app.features.auth.schemas import Phone

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
City = Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)]
Address = Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)]
Notes = Annotated[str, StringConstraints(strip_whitespace=True, max_length=5000)]


class ClientCreate(BaseModel):
    full_name: Name
    phone: Phone | None = None
    email: EmailStr | None = None
    city: City | None = None
    address: Address | None = None
    notes: Notes | None = None


class ClientUpdate(BaseModel):
    full_name: Name | None = None
    phone: Phone | None = None
    email: EmailStr | None = None
    city: City | None = None
    address: Address | None = None
    notes: Notes | None = None


class ClientOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    full_name: str
    phone: str | None
    email: str | None
    city: str | None
    address: str | None
    notes: str | None
    created_at: datetime
    # Bookings by stage (filled in on the client list): booked = confirmed or completed.
    booked: int = 0
    queries: int = 0
    closed: int = 0
