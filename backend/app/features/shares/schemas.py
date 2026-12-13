import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

from app.features.media.models import PhotoStatus

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Message = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]
Pin = Annotated[str, StringConstraints(pattern=r"^\d{4,8}$")]


class PhotoShareIn(BaseModel):
    title: Title
    order_id: uuid.UUID | None = Field(
        default=None, description="The booking it's made from; none: standalone"
    )
    expires_on: date = Field(description="Last day the link works, in the studio's time zone")
    pin: Pin | None = Field(default=None, description="4 to 8 digits; none: anyone with the link")
    message: Message | None = None


class PhotoShareUpdate(BaseModel):
    title: Title | None = None
    expires_on: date | None = None
    pin: Pin | None = Field(default=None, description="Set a new PIN")
    remove_pin: bool = False
    message: Message | None = None


class PhotoShareOut(BaseModel):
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
    drive_folder_url: str | None = Field(description="The share's folder of originals in Google Drive")
    cover_url: str | None
    created_at: datetime


class SharePhotoOut(BaseModel):
    id: uuid.UUID
    filename: str
    status: PhotoStatus
    size_bytes: int
    thumb_url: str | None
    kind: Literal["photo", "file"] = "photo"
    content_type: str | None = None


class PhotoShareDetail(PhotoShareOut):
    photos: list[SharePhotoOut]


class PublicSharePhoto(BaseModel):
    id: uuid.UUID
    width: int | None
    height: int | None
    thumb_url: str
    view_url: str
    download_url: str


class PublicShareFile(BaseModel):
    id: uuid.UUID
    filename: str
    size_bytes: int
    content_type: str
    download_url: str = Field(description="Google Drive download link, open until the share ends")


class PublicShare(BaseModel):
    title: str
    message: str | None
    studio_name: str
    studio_logo_url: str | None
    white_label: bool = Field(default=False, description="The studio hides Studio Slate on client pages")
    expires_at: datetime
    needs_pin: bool = Field(description="Ask for the PIN, then call open")
    photos: list[PublicSharePhoto] | None = Field(description="Null until the PIN is given")
    files: list[PublicShareFile] | None = Field(
        default=None, description="Files other than photos (RAW, edits, video, documents); null until the PIN"
    )


class OpenShareIn(BaseModel):
    pin: Annotated[str, StringConstraints(max_length=8)]


# --- uploads: originals straight to Drive, web copies made in the browser ------------------


WEB_IMAGE_TYPES = ("image/jpeg", "image/png", "image/webp", "image/heic", "image/heif")


class ShareFileIn(BaseModel):
    filename: Annotated[str, StringConstraints(min_length=1, max_length=255)]
    size_bytes: int = Field(gt=0, description="The original's size; Drive must report the same")
    content_type: Annotated[str, StringConstraints(max_length=80, pattern=r"^[\w.+-]+/[\w.+-]+$")] = Field(
        default="application/octet-stream",
        description=(
            "JPEG, PNG, WebP and HEIC photos get web copies and show in the gallery; any other file "
            "(RAW, PSD, video, PDF, ZIP...) is kept in Drive only and offered as a download"
        ),
    )

    @property
    def is_photo(self) -> bool:
        return self.content_type in WEB_IMAGE_TYPES


class ShareUploadsIn(BaseModel):
    files: list[ShareFileIn] = Field(min_length=1, max_length=50)


class SignedPut(BaseModel):
    url: str
    headers: dict[str, str]


class ShareUploadTicket(BaseModel):
    photo_id: uuid.UUID
    filename: str
    drive_upload_url: str = Field(
        description="PUT the original here (Google Drive resumable session); it never reaches our storage"
    )
    thumb: SignedPut | None = Field(description="PUT the 400 px WebP thumbnail here; null for a file")
    display: SignedPut | None = Field(description="PUT the 2048 px WebP display copy here; null for a file")


class ShareUploadsOut(BaseModel):
    tickets: list[ShareUploadTicket]
    already_there: list[str] = Field(description="Files this share already has (same name and size)")
    rejected: list[str]


class ShareUploadDone(BaseModel):
    drive_file_id: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_\-]{10,128}$")]
    width: int | None = Field(default=None, gt=0, le=2048, description="The display copy's size; photos only")
    height: int | None = Field(default=None, gt=0, le=2048)
