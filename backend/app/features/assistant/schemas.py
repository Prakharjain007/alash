"""Shared assistant request, proposal and provider response contracts."""

import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.features.clients.schemas import City, Company, Name
from app.features.crm.models import TaskPriority

Language = Literal[
    "auto", "en", "hi", "ta", "te", "kn", "ml", "hinglish", "tanglish", "tenglish", "kanglish", "manglish"
]
SpeechLanguage = Literal["auto", "en", "hi", "hi-to-en", "ta", "te", "kn", "ml"]


class ChatInput(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    language: Language = "auto"


class ApplyInput(BaseModel):
    token: str = Field(min_length=1, max_length=8192)


class Transcript(BaseModel):
    text: str


class Edit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    client_id: uuid.UUID
    field: Literal["city", "company"]
    value: str = Field(min_length=1, max_length=160)


class NewClient(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["client"]
    name: Name
    city: City | None = None
    company: Company | None = None


class NewTask(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    kind: Literal["task"]
    name: str = Field(min_length=1, max_length=200)
    priority: TaskPriority = TaskPriority.NORMAL


class Draft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    answer: str = Field(min_length=1, max_length=3000)
    edit: Edit | None = None
    create: NewClient | NewTask | None = None


class GroundedDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    answer: str = Field(min_length=1, max_length=3000)
    sources: list[int] = Field(max_length=8)


class Change(BaseModel):
    field: str
    before: str | None
    after: str


class Proposal(BaseModel):
    token: str
    changes: list[Change]
    summary: str


class ChatResponse(BaseModel):
    answer: str
    proposal: Proposal | None = None
