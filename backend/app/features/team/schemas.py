import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.core.permissions import Capability, Role
from app.features.auth.schemas import Email

AssignableRole = Literal["manager", "photographer", "editor", "sales", "accountant", "viewer"]


class MemberOut(BaseModel):
    id: uuid.UUID  # membership id
    user_id: uuid.UUID
    full_name: str | None
    email: str | None
    phone: str | None
    role: Role
    joined_at: datetime
    capabilities: list[str] = Field(default_factory=list, description="What this member may do now")
    custom_access: bool = Field(default=False, description="True when the studio set their own access list")


class AccessUpdate(BaseModel):
    """The member's own access list; null goes back to their role's defaults."""

    capabilities: list[Capability] | None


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
