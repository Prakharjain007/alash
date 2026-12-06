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
    quota_limit: int | None = Field(
        default=None, description="Account storage in bytes; none: unknown or unlimited"
    )
    quota_used: int | None = None
    free_bytes: int | None = Field(
        default=None, description="From Google's last figures; none: unknown or unlimited"
    )
    full: bool = Field(default=False, description="Drive said its storage is full")
    quota_checked_at: datetime | None = None


class DriveStatusOut(BaseModel):
    configured: bool
    connected: bool = Field(description="At least one active Drive")
    status: DriveStatus | None = Field(description="The default Drive's status")
    google_email: str | None = Field(description="The default Drive's account")
    last_error: str | None
    waiting_photos: int
    accounts: list[DriveAccountOut] = Field(default_factory=list)
    spillover: bool = Field(default=True, description="Use the next Drive with room when one is full")


class DriveSettingsIn(BaseModel):
    spillover: bool


class DriveOrderIn(BaseModel):
    """Every connected Drive, in the order they are used. The first becomes the active one."""

    ids: list[uuid.UUID] = Field(min_length=1, max_length=20)


class DriveRoom(BaseModel):
    id: uuid.UUID
    google_email: str | None
    free_bytes: int | None
    full: bool


class DriveSpaceOut(BaseModel):
    """Where a folder's new originals go and how much room is there, shown before uploading."""

    connection_id: uuid.UUID | None = Field(description="None: no Google Drive connected yet")
    google_email: str | None
    free_bytes: int | None = Field(description="None: unknown or unlimited")
    full: bool
    checked_at: datetime | None
    spillover: bool
    others: list[DriveRoom] = Field(description="The studio's other active Drives")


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


class PartUrl(BaseModel):
    part_number: int = Field(description="1-based")
    url: str = Field(description="Signed PUT URL for this part's bytes; short-lived")


class UploadTicket(BaseModel):
    """A resumable multipart upload: PUT each part's bytes to its URL (any order, in parallel),
    then call complete. Keep `upload_token` to resume later (it lasts days; the URLs minutes)."""

    photo_id: uuid.UUID
    filename: str
    upload_token: str
    part_size: int = Field(description="Bytes per part; the last part holds the rest")
    part_count: int
    parts: list[PartUrl]


class ResumeIn(BaseModel):
    upload_token: Annotated[str, StringConstraints(min_length=10, max_length=2000)]


class ResumeOut(BaseModel):
    """Where an upload stands: parts storage already has, and fresh URLs for the rest."""

    photo_id: uuid.UUID
    completed: bool = Field(description="Already confirmed; nothing left to send")
    part_size: int
    part_count: int
    done_parts: list[int]
    parts: list[PartUrl] = Field(description="Signed URLs for the parts still missing")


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


class FailedPhoto(BaseModel):
    id: uuid.UUID
    filename: str
    error: str | None


class FolderSummary(BaseModel):
    """A folder's photos as counts (the studio's Photos tab shows progress, not thumbnails)."""

    total: int = Field(description="Photos that finished uploading")
    ready: int = Field(description="Processed: web copies made")
    processing: int
    failed: int
    in_drive: int = Field(description="Originals saved to Google Drive")
    drive_waiting: int = Field(description="Queued or paused for Drive (quota, connection)")
    drive_failed: int
    drive_not_connected: int
    failed_photos: list[FailedPhoto] = Field(description="Up to 50 photos that couldn't be processed")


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
