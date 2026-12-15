"""Development-only stand-in for R2 presigned URLs. Mounted only when STORAGE_PROVIDER=local."""

from fastapi import APIRouter, Request, Response, status
from fastapi.responses import FileResponse

from app.core.errors import ForbiddenError, NotFoundError, PayloadTooLargeError, UnprocessableError
from app.integrations.storage import LocalStorage, get_storage

router = APIRouter(prefix="/storage/local", tags=["storage (dev only)"], include_in_schema=False)


def _local() -> LocalStorage:
    storage = get_storage()
    assert isinstance(storage, LocalStorage)
    return storage


@router.put("/{token}", status_code=status.HTTP_204_NO_CONTENT)
async def put_object(token: str, request: Request) -> Response:
    storage = _local()
    payload = storage.verify(token, "put")
    if payload is None:
        raise ForbiddenError("Upload link is invalid or has expired.")
    if request.headers.get("content-type") != payload["ct"]:
        raise UnprocessableError("Content-Type does not match the upload link.")
    data = bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data) > int(payload["max"]):
            raise PayloadTooLargeError()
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
