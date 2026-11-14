"""Object storage behind one interface (STORAGE_DESIGN.md).

- `r2`: Cloudflare R2 through its S3-compatible API. Buckets are private; the browser only
  ever gets short-lived presigned URLs.
- `local`: development/test only. Files live under STORAGE_LOCAL_DIR, and "presigned" URLs
  are HMAC-signed API URLs served by `local_storage_router`. Settings refuse it in production.

Photo uploads are multipart (fixed-size parts, each PUT to its own signed URL) so an interrupted
upload resumes from the parts storage already holds: `list_parts` is the record of what arrived.
On R2 a bucket lifecycle rule aborts multipart uploads left unfinished (STORAGE_DESIGN.md).
"""

import asyncio
import re
import shutil
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol
from urllib.parse import quote

import structlog

from app.core import security
from app.core.config import Settings, get_settings

log = structlog.get_logger(__name__)

_KEY_RE = re.compile(r"^[a-z0-9][a-z0-9/_.\-]{0,299}$")


@dataclass(frozen=True)
class PresignedUpload:
    url: str
    method: str
    headers: dict[str, str]
    expires_in: int


@dataclass(frozen=True)
class UploadedPart:
    number: int
    size: int
    etag: str


class MultipartUploadGone(Exception):
    """The multipart upload doesn't exist: never started, aborted, expired or already completed."""


@dataclass(frozen=True)
class ObjectInfo:
    size: int
    content_type: str | None


class Storage(Protocol):
    def presign_upload(self, key: str, content_type: str, max_bytes: int) -> PresignedUpload: ...
    def presign_download(
        self, key: str, ttl_seconds: int | None = None, filename: str | None = None
    ) -> str: ...
    async def head(self, key: str) -> ObjectInfo | None: ...
    async def read_prefix(self, key: str, length: int) -> bytes: ...
    async def delete(self, key: str) -> None: ...
    async def get(self, key: str) -> bytes: ...
    async def put(self, key: str, data: bytes, content_type: str) -> None: ...
    async def put_file(self, key: str, path: Path, content_type: str) -> None: ...
    async def delete_prefix(self, prefix: str) -> int: ...
    async def create_multipart(self, key: str, content_type: str) -> str: ...
    def presign_part(self, key: str, upload_id: str, part_number: int, max_bytes: int) -> str: ...
    async def list_parts(self, key: str, upload_id: str) -> list[UploadedPart]: ...
    async def complete_multipart(self, key: str, upload_id: str, parts: list[UploadedPart]) -> None: ...
    async def abort_multipart(self, key: str, upload_id: str) -> None: ...


def validate_key(key: str) -> str:
    if not _KEY_RE.match(key) or ".." in key:
        raise ValueError("unsafe object key")
    return key


class R2Storage:
    def __init__(self, settings: Settings) -> None:
        import boto3
        from botocore.config import Config

        assert settings.r2_secret_access_key is not None
        self._bucket = settings.r2_bucket
        self._ttl = settings.signed_url_ttl_seconds
        self._client: Any = boto3.client(
            "s3",
            endpoint_url=f"https://{settings.r2_account_id}.r2.cloudflarestorage.com",
            aws_access_key_id=settings.r2_access_key_id,
            aws_secret_access_key=settings.r2_secret_access_key.get_secret_value(),
            region_name="auto",
            config=Config(signature_version="s3v4", retries={"max_attempts": 3, "mode": "standard"}),
        )

    def presign_upload(self, key: str, content_type: str, max_bytes: int) -> PresignedUpload:
        # R2 doesn't support POST policies, so size is enforced on confirm via head().
        url = self._client.generate_presigned_url(
            "put_object",
            Params={"Bucket": self._bucket, "Key": validate_key(key), "ContentType": content_type},
            ExpiresIn=self._ttl,
        )
        return PresignedUpload(
            url=url, method="PUT", headers={"Content-Type": content_type}, expires_in=self._ttl
        )

    def presign_download(self, key: str, ttl_seconds: int | None = None, filename: str | None = None) -> str:
        params = {"Bucket": self._bucket, "Key": validate_key(key)}
        if filename:
            params["ResponseContentDisposition"] = f"attachment; filename*=UTF-8''{quote(filename)}"
        url: str = self._client.generate_presigned_url(
            "get_object", Params=params, ExpiresIn=ttl_seconds or self._ttl
        )
        return url

    async def head(self, key: str) -> ObjectInfo | None:
        from botocore.exceptions import ClientError

        try:
            result = await asyncio.to_thread(
                self._client.head_object, Bucket=self._bucket, Key=validate_key(key)
            )
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") in ("404", "NoSuchKey", "NotFound"):
                return None
            raise
        return ObjectInfo(size=int(result["ContentLength"]), content_type=result.get("ContentType"))

    async def read_prefix(self, key: str, length: int) -> bytes:
        result = await asyncio.to_thread(
            self._client.get_object,
            Bucket=self._bucket,
            Key=validate_key(key),
            Range=f"bytes=0-{length - 1}",
        )
        body: bytes = await asyncio.to_thread(result["Body"].read)
        return body

    async def delete(self, key: str) -> None:
        await asyncio.to_thread(self._client.delete_object, Bucket=self._bucket, Key=validate_key(key))

    async def get(self, key: str) -> bytes:
        """The object's bytes; FileNotFoundError when it doesn't exist (same as local storage)."""
        from botocore.exceptions import ClientError

        try:
            result = await asyncio.to_thread(
                self._client.get_object, Bucket=self._bucket, Key=validate_key(key)
            )
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") in ("404", "NoSuchKey", "NotFound"):
                raise FileNotFoundError(key) from None
            raise
        body: bytes = await asyncio.to_thread(result["Body"].read)
        return body

    async def delete_prefix(self, prefix: str) -> int:
        removed = 0
        paginator = self._client.get_paginator("list_objects_v2")
        pages = await asyncio.to_thread(
            lambda: list(paginator.paginate(Bucket=self._bucket, Prefix=validate_key(prefix)))
        )
        for page in pages:
            keys = [{"Key": o["Key"]} for o in page.get("Contents", [])]
            if keys:
                await asyncio.to_thread(
                    self._client.delete_objects, Bucket=self._bucket, Delete={"Objects": keys}
                )
                removed += len(keys)
        return removed

    async def put(self, key: str, data: bytes, content_type: str) -> None:
        await asyncio.to_thread(
            self._client.put_object,
            Bucket=self._bucket,
            Key=validate_key(key),
            Body=data,
            ContentType=content_type,
            CacheControl="private, max-age=31536000, immutable",
        )

    async def put_file(self, key: str, path: Path, content_type: str) -> None:
        """Uploads a file from disk in parts, without reading it into memory."""
        await asyncio.to_thread(
            self._client.upload_file,
            str(path),
            self._bucket,
            validate_key(key),
            ExtraArgs={"ContentType": content_type, "CacheControl": "private, max-age=86400"},
        )

    # --- multipart (resumable photo uploads) ---------------------------------------------------

    @staticmethod
    def _gone(exc: Exception) -> bool:
        code = getattr(exc, "response", {}).get("Error", {}).get("Code")
        return code in ("NoSuchUpload", "404", "NotFound")

    async def create_multipart(self, key: str, content_type: str) -> str:
        result = await asyncio.to_thread(
            self._client.create_multipart_upload,
            Bucket=self._bucket,
            Key=validate_key(key),
            ContentType=content_type,
            CacheControl="private, max-age=86400",
        )
        return str(result["UploadId"])

    def presign_part(self, key: str, upload_id: str, part_number: int, max_bytes: int) -> str:
        url: str = self._client.generate_presigned_url(
            "upload_part",
            Params={
                "Bucket": self._bucket,
                "Key": validate_key(key),
                "UploadId": upload_id,
                "PartNumber": part_number,
            },
            ExpiresIn=self._ttl,
        )
        return url

    async def list_parts(self, key: str, upload_id: str) -> list[UploadedPart]:
        from botocore.exceptions import ClientError

        parts: list[UploadedPart] = []
        marker = 0
        while True:
            try:
                page = await asyncio.to_thread(
                    self._client.list_parts,
                    Bucket=self._bucket,
                    Key=validate_key(key),
                    UploadId=upload_id,
                    PartNumberMarker=marker,
                )
            except ClientError as exc:
                if self._gone(exc):
                    raise MultipartUploadGone(key) from None
                raise
            parts += [
                UploadedPart(number=int(p["PartNumber"]), size=int(p["Size"]), etag=str(p["ETag"]))
                for p in page.get("Parts", [])
            ]
            if not page.get("IsTruncated"):
                return parts
            marker = int(page["NextPartNumberMarker"])

    async def complete_multipart(self, key: str, upload_id: str, parts: list[UploadedPart]) -> None:
        from botocore.exceptions import ClientError

        try:
            await asyncio.to_thread(
                self._client.complete_multipart_upload,
                Bucket=self._bucket,
                Key=validate_key(key),
                UploadId=upload_id,
                MultipartUpload={"Parts": [{"ETag": p.etag, "PartNumber": p.number} for p in parts]},
            )
        except ClientError as exc:
            if self._gone(exc):
                raise MultipartUploadGone(key) from None
            raise

    async def abort_multipart(self, key: str, upload_id: str) -> None:
        from botocore.exceptions import ClientError

        try:
            await asyncio.to_thread(
                self._client.abort_multipart_upload,
                Bucket=self._bucket,
                Key=validate_key(key),
                UploadId=upload_id,
            )
        except ClientError as exc:
            if not self._gone(exc):
                raise


class LocalStorage:
    def __init__(self, settings: Settings) -> None:
        self._root = Path(settings.storage_local_dir).resolve()
        self._secret = settings.secret_key.get_secret_value()
        self._base = settings.api_public_url.rstrip("/")
        self._upload_base = (settings.storage_local_upload_url or settings.api_public_url).rstrip("/")
        self._ttl = settings.signed_url_ttl_seconds

    def path_for(self, key: str) -> Path:
        path = (self._root / validate_key(key)).resolve()
        if self._root not in path.parents:
            raise ValueError("unsafe object key")
        return path

    def _token(self, op: str, key: str, ttl: int, **extra: object) -> str:
        return security.sign_payload(self._secret, {"op": op, "key": validate_key(key), **extra}, ttl)

    def verify(self, token: str, op: str) -> dict[str, Any] | None:
        payload = security.verify_signed_payload(self._secret, token)
        if payload is None or payload.get("op") != op:
            return None
        return payload

    def presign_upload(self, key: str, content_type: str, max_bytes: int) -> PresignedUpload:
        token = self._token("put", key, self._ttl, ct=content_type, max=max_bytes)
        return PresignedUpload(
            url=f"{self._upload_base}/api/v1/storage/local/{token}",
            method="PUT",
            headers={"Content-Type": content_type},
            expires_in=self._ttl,
        )

    def presign_download(self, key: str, ttl_seconds: int | None = None, filename: str | None = None) -> str:
        extra = {"fn": filename} if filename else {}
        token = self._token("get", key, ttl_seconds or self._ttl, **extra)
        return f"{self._base}/api/v1/storage/local/{token}"

    async def head(self, key: str) -> ObjectInfo | None:
        path = self.path_for(key)
        if not path.is_file():
            return None
        meta = path.with_name(path.name + ".type")
        content_type = meta.read_text() if meta.is_file() else None
        return ObjectInfo(size=path.stat().st_size, content_type=content_type)

    async def read_prefix(self, key: str, length: int) -> bytes:
        with self.path_for(key).open("rb") as handle:
            return handle.read(length)

    async def get(self, key: str) -> bytes:
        return await asyncio.to_thread(self.path_for(key).read_bytes)

    async def put(self, key: str, data: bytes, content_type: str) -> None:
        await self.write(key, data, content_type)

    async def delete_prefix(self, prefix: str) -> int:

        folder = (self._root / validate_key(prefix.rstrip("/"))).resolve()
        if self._root not in folder.parents or not folder.is_dir():
            return 0
        count = sum(1 for _ in folder.rglob("*") if _.is_file())
        shutil.rmtree(folder)
        return count

    async def write(self, key: str, data: bytes, content_type: str) -> None:
        path = self.path_for(key)

        def write() -> None:  # off the event loop: photos are tens of MB
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            path.with_name(path.name + ".type").write_text(content_type)

        await asyncio.to_thread(write)

    async def put_file(self, key: str, path: Path, content_type: str) -> None:
        target = self.path_for(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        await asyncio.to_thread(shutil.copyfile, path, target)
        target.with_name(target.name + ".type").write_text(content_type)

    async def delete(self, key: str) -> None:
        path = self.path_for(key)
        path.unlink(missing_ok=True)
        path.with_name(path.name + ".type").unlink(missing_ok=True)

    # --- multipart: parts are files under multipart/<upload id>/, joined on completion ----------

    def _parts_dir(self, upload_id: str) -> Path:
        if not re.fullmatch(r"[0-9a-f]{32}", upload_id):
            raise MultipartUploadGone(upload_id)
        return self.path_for(f"multipart/{upload_id}")

    def _meta(self, key: str, upload_id: str) -> tuple[Path, str]:
        folder = self._parts_dir(upload_id)
        meta = folder / "upload.key"
        if not meta.is_file():
            raise MultipartUploadGone(key)
        stored_key, content_type = meta.read_text().split("\n", 1)
        if stored_key != key:
            raise MultipartUploadGone(key)
        return folder, content_type

    async def create_multipart(self, key: str, content_type: str) -> str:
        upload_id = uuid.uuid4().hex
        folder = self._parts_dir(upload_id)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "upload.key").write_text(f"{validate_key(key)}\n{content_type}")
        return upload_id

    def presign_part(self, key: str, upload_id: str, part_number: int, max_bytes: int) -> str:
        token = self._token("part", key, self._ttl, uid=upload_id, n=part_number, max=max_bytes)
        return f"{self._upload_base}/api/v1/storage/local/{token}"

    async def write_part(self, key: str, upload_id: str, part_number: int, data: bytes) -> None:
        folder, _ = self._meta(key, upload_id)

        def write() -> None:  # write, then rename: a half-written part never counts as uploaded
            tmp = folder / f"{part_number:05d}.tmp"
            tmp.write_bytes(data)
            tmp.replace(folder / f"{part_number:05d}.part")

        await asyncio.to_thread(write)

    async def list_parts(self, key: str, upload_id: str) -> list[UploadedPart]:
        folder, _ = self._meta(key, upload_id)
        return [
            UploadedPart(number=int(p.stem), size=p.stat().st_size, etag=str(p.stat().st_size))
            for p in sorted(folder.glob("*.part"))
        ]

    async def complete_multipart(self, key: str, upload_id: str, parts: list[UploadedPart]) -> None:
        folder, content_type = self._meta(key, upload_id)
        target = self.path_for(key)

        def join() -> None:
            target.parent.mkdir(parents=True, exist_ok=True)
            tmp = target.with_name(target.name + ".joining")
            with tmp.open("wb") as out:
                for part in parts:
                    with (folder / f"{part.number:05d}.part").open("rb") as src:
                        shutil.copyfileobj(src, out, 1024 * 1024)
            tmp.replace(target)
            target.with_name(target.name + ".type").write_text(content_type)
            shutil.rmtree(folder, ignore_errors=True)

        await asyncio.to_thread(join)

    async def abort_multipart(self, key: str, upload_id: str) -> None:
        try:
            folder, _ = self._meta(key, upload_id)
        except MultipartUploadGone:
            return
        await asyncio.to_thread(shutil.rmtree, folder, True)

    def remove_stale_multipart(self, older_than_seconds: int) -> int:
        """Deletes unfinished local multipart uploads older than the resume window (hourly)."""
        root = self._root / "multipart"
        if not root.is_dir():
            return 0
        cutoff = time.time() - older_than_seconds
        stale = [d for d in root.iterdir() if d.is_dir() and d.stat().st_mtime < cutoff]
        for folder in stale:
            shutil.rmtree(folder, ignore_errors=True)
        return len(stale)


_storage: Storage | None = None


def get_storage() -> Storage:
    global _storage
    if _storage is None:
        settings = get_settings()
        _storage = R2Storage(settings) if settings.storage_provider == "r2" else LocalStorage(settings)
    return _storage


# Image types we accept, identified by their leading bytes (never by the client's claim alone).
IMAGE_SIGNATURES: dict[str, tuple[bytes, ...]] = {
    "image/png": (b"\x89PNG\r\n\x1a\n",),
    "image/jpeg": (b"\xff\xd8\xff",),
    "image/webp": (b"RIFF",),  # plus "WEBP" at offset 8, checked below
}


def sniff_image(prefix: bytes) -> str | None:
    if prefix.startswith(IMAGE_SIGNATURES["image/png"][0]):
        return "image/png"
    if prefix.startswith(IMAGE_SIGNATURES["image/jpeg"][0]):
        return "image/jpeg"
    if prefix[:4] == b"RIFF" and prefix[8:12] == b"WEBP":
        return "image/webp"
    return None
