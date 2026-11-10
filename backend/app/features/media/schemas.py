import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

from app.features.media.models import DriveStatus, DriveSync, PhotoStatus

FolderName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


class DriveAccountOut(BaseModel):
    id: uuid.UUID
    google_email: str | None
    status: DriveStatus
    is_default: bool
    last_error: str | None


class DriveStatusOut(BaseModel):
    configured: bool
    connected: bool = Field(description="At least one active Drive")
    status: DriveStatus | None = Field(description="The default Drive's status")
    google_email: str | None = Field(description="The default Drive's account")
    last_error: str | None
    waiting_photos: int
    accounts: list[DriveAccountOut] = Field(default_factory=list)


class DriveAccountPatch(BaseModel):
    is_default: Literal[True]


class OrderDriveIn(BaseModel):
    connection_id: uuid.UUID | None = Field(
        description="Drive for this booking's originals; null: studio default"
    )


class OrderDriveOut(BaseModel):
    connection_id: uuid.UUID | None


class FolderIn(BaseModel):
    name: FolderName


class FolderUpdate(BaseModel):
    name: FolderName | None = None
    hidden: bool | None = None
    drive_connection_id: uuid.UUID | None = Field(
        default=None, description="This folder's Drive; send null to follow the booking's Drive"
    )
    position: Annotated[int, Field(ge=0, le=1000)] | None = None


class FolderOut(BaseModel):
    id: uuid.UUID
    name: str
    function_id: uuid.UUID | None
    position: int
    hidden: bool
    photo_count: int
    cover_url: str | None
    drive_connection_id: uuid.UUID | None = None


class FileIn(BaseModel):
    filename: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
    size_bytes: Annotated[int, Field(gt=0)]
    content_type: Annotated[str, StringConstraints(max_length=80)]


class UploadBatchIn(BaseModel):
    files: Annotated[list[FileIn], Field(min_length=1, max_length=200)]


class UploadTicket(BaseModel):
    photo_id: uuid.UUID
    filename: str
    upload_url: str
    method: str
    headers: dict[str, str]


class UploadBatchOut(BaseModel):
    tickets: list[UploadTicket]
    rejected: list[str] = Field(description="Files refused before upload, with the reason")


class PhotoOut(BaseModel):
    id: uuid.UUID
    folder_id: uuid.UUID
    original_filename: str
    is_raw: bool
    status: PhotoStatus
    error: str | None
    width: int | None
    height: int | None
    taken_at: datetime | None
    thumb_url: str | None
    display_url: str | None
    drive_status: DriveSync
    size_bytes: int


class PhotoPage(BaseModel):
    items: list[PhotoOut]
    total: int
    limit: int
    offset: int


class DriveImportIn(BaseModel):
    file_ids: Annotated[
        list[Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_\-]{10,128}$")]],
        Field(min_length=1, max_length=500),
    ]


class DriveImportOut(BaseModel):
    queued: int


class PickerConfig(BaseModel):
    client_id: str | None
    api_key: str | None
    # Google Cloud project number (the client ID's numeric prefix). Picker must send it so that
    # files picked under the drive.file scope become readable by this app.
    app_id: str | None
