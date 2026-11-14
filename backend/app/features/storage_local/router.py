"""Development-only stand-in for R2 presigned URLs. Mounted only when STORAGE_PROVIDER=local."""

from fastapi import APIRouter, Request, Response, status
from fastapi.responses import FileResponse

from app.core.errors import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    PayloadTooLargeError,
    UnprocessableError,
)
from app.integrations.storage import LocalStorage, MultipartUploadGone, get_storage

router = APIRouter(prefix="/storage/local", tags=["storage (dev only)"], include_in_schema=False)


def _local() -> LocalStorage:
    storage = get_storage()
    assert isinstance(storage, LocalStorage)
    return storage


@router.put("/{token}", status_code=status.HTTP_204_NO_CONTENT)
async def put_object(token: str, request: Request) -> Response:
    storage = _local()
    part = storage.verify(token, "part")  # one part of a multipart upload (like R2's UploadPart)
    payload = part or storage.verify(token, "put")
    if payload is None:
        raise ForbiddenError("Upload link is invalid or has expired.")
    if part is None and request.headers.get("content-type") != payload["ct"]:
        raise UnprocessableError("Content-Type does not match the upload link.")
    data = bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data) > int(payload["max"]):
            raise PayloadTooLargeError()
    if part is not None:
        try:
            await storage.write_part(str(part["key"]), str(part["uid"]), int(part["n"]), bytes(data))
        except MultipartUploadGone:
            raise ConflictError("This upload has ended. Start it again.", code="upload_expired") from None
    else:
        await storage.write(str(payload["key"]), bytes(data), str(payload["ct"]))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{token}")
async def get_object(token: str) -> FileResponse:
    storage = _local()
    payload = storage.verify(token, "get")
    if payload is None:
        raise ForbiddenError("Download link is invalid or has expired.")
    info = await storage.head(str(payload["key"]))
    if info is None:
        raise NotFoundError()
    return FileResponse(
        storage.path_for(str(payload["key"])),
        media_type=info.content_type,
        filename=str(payload["fn"]) if payload.get("fn") else None,
        headers={"Cache-Control": "private, max-age=300"},
    )
