import re
import uuid
from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from app.core.permissions import Role

_PHONE_RE = re.compile(r"^\+[1-9]\d{7,14}$")


def _normalise_phone(value: str) -> str:
    digits = re.sub(r"[\s\-()]", "", value)
    if re.fullmatch(r"[6-9]\d{9}", digits):  # bare Indian mobile number
        digits = "+91" + digits
    if not _PHONE_RE.match(digits):
        raise ValueError("Enter a valid mobile number with country code, e.g. +919812345678")
    return digits


Phone = Annotated[str, AfterValidator(_normalise_phone)]
Password = Annotated[str, StringConstraints(min_length=10, max_length=128)]
FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


def _lower_email(value: str) -> str:
    return value.lower()


Email = Annotated[EmailStr, AfterValidator(_lower_email)]


class RegisterRequest(BaseModel):
    email: Email
    password: Password
    full_name: FullName


class LoginRequest(BaseModel):
    email: Email
    password: Annotated[str, StringConstraints(min_length=1, max_length=128)]


class OtpRequest(BaseModel):
    phone: Phone


class OtpVerifyRequest(BaseModel):
    phone: Phone
    code: Annotated[str, StringConstraints(pattern=r"^\d{6}$")]


class PasswordResetRequest(BaseModel):
    email: Email


class PasswordResetConfirm(BaseModel):
    token: Annotated[str, StringConstraints(min_length=20, max_length=100)]
    password: Password


class EmailVerifyRequest(BaseModel):
    token: Annotated[str, StringConstraints(min_length=20, max_length=100)]


class ProfileUpdate(BaseModel):
    full_name: FullName


class ActiveStudioRequest(BaseModel):
    studio_id: uuid.UUID


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str | None
    email_verified: bool
    phone: str | None
    full_name: str | None
    has_password: bool
    has_google: bool
    is_superadmin: bool = False


class ActiveStudioOut(BaseModel):
    id: uuid.UUID
    name: str
    role: Role
    capabilities: list[str]
    onboarding_completed: bool
    letterhead_ready: bool = Field(
        description="A letterhead with its state is set up, so invoices and quotations print properly",
    )


class MeOut(BaseModel):
    user: UserOut
    active_studio: ActiveStudioOut | None
    studio_count: int


class MessageOut(BaseModel):
    message: str
    expires_at: datetime | None = Field(default=None)
