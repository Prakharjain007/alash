"""Shared assistant request, proposal and provider response contracts."""

import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Language = Literal[
    "auto", "en", "hi", "ta", "te", "kn", "ml", "hinglish", "tanglish", "tenglish", "kanglish", "manglish"
]


class ChatInput(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    language: Language = "auto"


class ApplyInput(BaseModel):
    token: str = Field(min_length=1, max_length=8192)


class Edit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    client_id: uuid.UUID
    field: Literal["city", "company"]
    value: str = Field(min_length=1, max_length=160)


class Draft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    answer: str = Field(min_length=1, max_length=3000)
    edit: Edit | None = None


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
