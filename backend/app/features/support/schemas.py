import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

Topic = Literal[
    "bookings",
    "billing",
    "photos",
    "selection",
    "guest_ai",
    "shares",
    "invitations",
    "team",
    "account",
    "other",
]
Status = Literal["open", "answered", "closed"]


class QuestionIn(BaseModel):
    topic: Topic = "other"
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=2000)]
    page: Annotated[str, StringConstraints(max_length=200, pattern=r"^/[\w\-/?=&.%]*$")] | None = Field(
        default=None, description="The app path the person was on (no host)"
    )


class QuestionOut(BaseModel):
    id: uuid.UUID
    topic: Topic
    question: str
    status: Status
    answer: str | None
    answered_at: datetime | None
    created_at: datetime


class AdminQuestion(QuestionOut):
    studio_id: uuid.UUID
    studio_name: str
    asked_by_email: str | None
    asked_by_name: str | None
    page: str | None


class AnswerIn(BaseModel):
    answer: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=4000)]


class StatusIn(BaseModel):
    status: Status
