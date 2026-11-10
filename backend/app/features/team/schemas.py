import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.core.permissions import Role
from app.features.auth.schemas import Email

AssignableRole = Literal["manager", "photographer", "editor"]


class MemberOut(BaseModel):
    id: uuid.UUID  # membership id
    user_id: uuid.UUID
    full_name: str | None
    email: str | None
    phone: str | None
    role: Role
    joined_at: datetime


class MemberUpdate(BaseModel):
    role: AssignableRole


class InvitationCreate(BaseModel):
    email: Email
    role: AssignableRole


class InvitationOut(BaseModel):
    id: uuid.UUID
    email: str
    role: Role
    created_at: datetime
    expires_at: datetime


class InvitationPreview(BaseModel):
    studio_name: str
    role: Role
    email: str
    expires_at: datetime


class InvitationAccepted(BaseModel):
    studio_id: uuid.UUID
    studio_name: str
    role: Role
