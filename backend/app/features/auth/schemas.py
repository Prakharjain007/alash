import re
import uuid
from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from app.core.permissions import Role
from app.core.region import Country, Currency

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


def _same_site_path(value: str | None) -> str | None:
    """A path on this site only (e.g. /invite/abc); anything else is dropped."""
    if not value or not value.startswith("/") or value.startswith("//") or "\\" in value:
        return None
    return value


class RegisterRequest(BaseModel):
    email: Email
    password: Password
    full_name: FullName
    studio_name: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)] | None
    ) = None
    country: Country | None = Field(
        default=None, description="Where the studio works: sets currency, phone code, tax and time zone"
    )
    next: Annotated[str | None, StringConstraints(max_length=300), AfterValidator(_same_site_path)] = None


class SignupConfirmRequest(BaseModel):
    token: Annotated[str, StringConstraints(min_length=20, max_length=200)]


class LoginRequest(BaseModel):
    email: Email
    password: Annotated[str, StringConstraints(min_length=1, max_length=128)]


class OtpRequest(BaseModel):
    phone: Phone


class OtpVerifyRequest(BaseModel):
    phone: Phone
    code: Annotated[str, StringConstraints(pattern=r"^\d{6}$")]


class MpinLoginRequest(BaseModel):
    phone: Phone
    pin: Annotated[str, StringConstraints(pattern=r"^[0-9]{6}$")]


class MpinSetupRequest(MpinLoginRequest):
    code: Annotated[str, StringConstraints(pattern=r"^[0-9]{6}$")]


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
    has_mpin: bool = False
    is_superadmin: bool = False


class ActiveStudioOut(BaseModel):
    id: uuid.UUID
    name: str
    role: Role
    capabilities: list[str]
    onboarding_completed: bool
    country: Country = "IN"
    currency: Currency = "INR"
    timezone: str = "Asia/Kolkata"
    letterhead_ready: bool = Field(
        description="A letterhead is set up (in India, with its state), so documents print properly",
    )
    payments_ready: bool = Field(
        default=False, description="A letterhead has a UPI ID or bank details, so clients know how to pay"
    )


class MeOut(BaseModel):
    user: UserOut
    active_studio: ActiveStudioOut | None
    studio_count: int


class SignInMethods(BaseModel):
    """Which sign-in options this deployment offers (the sign-in page hides the rest)."""

    google: bool
    phone: bool


class MessageOut(BaseModel):
    message: str
    expires_at: datetime | None = Field(default=None)


class SignupConfirmOut(BaseModel):
    """The new account, signed in; the studio name and page to continue to from sign-up."""

    me: MeOut
    studio_name: str | None
    country: Country | None = None
    next: str | None
