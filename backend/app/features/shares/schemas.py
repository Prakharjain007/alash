import uuid
from datetime import date, datetime
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from app.features.media.models import PhotoStatus

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Message = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]
Pin = Annotated[str, StringConstraints(pattern=r"^\d{4,8}$")]


class ShareIn(BaseModel):
    title: Title
    order_id: uuid.UUID | None = Field(
        default=None, description="The booking it's made from; none: standalone"
    )
    expires_on: date = Field(description="Last day the link works, in the studio's time zone")
    pin: Pin | None = Field(default=None, description="4 to 8 digits; none: anyone with the link")
    message: Message | None = None


class ShareUpdate(BaseModel):
    title: Title | None = None
    expires_on: date | None = None
    pin: Pin | None = Field(default=None, description="Set a new PIN")
    remove_pin: bool = False
    message: Message | None = None


class ShareOut(BaseModel):
    id: uuid.UUID
    title: str
    message: str | None
    order_id: uuid.UUID | None
    order_title: str | None
    folder_id: uuid.UUID = Field(description="Upload the share's photos to this folder")
    link: str
    has_pin: bool
    expires_at: datetime
    expired: bool
    photo_count: int = Field(description="Uploaded photos, ready or still being prepared")
    ready_count: int
    cover_url: str | None
    created_at: datetime


class SharePhotoOut(BaseModel):
    id: uuid.UUID
    filename: str
    status: PhotoStatus
    size_bytes: int
    thumb_url: str | None


class ShareDetail(ShareOut):
    photos: list[SharePhotoOut]


class PublicSharePhoto(BaseModel):
    id: uuid.UUID
    width: int | None
    height: int | None
    thumb_url: str
    view_url: str
    download_url: str


class PublicShare(BaseModel):
    title: str
    message: str | None
    studio_name: str
    studio_logo_url: str | None
    expires_at: datetime
    needs_pin: bool = Field(description="Ask for the PIN, then call open")
    photos: list[PublicSharePhoto] | None = Field(description="Null until the PIN is given")


class OpenShareIn(BaseModel):
    pin: Annotated[str, StringConstraints(max_length=8)]
