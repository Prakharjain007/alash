"""Object storage behind one interface (STORAGE_DESIGN.md).

- `r2`: Cloudflare R2 through its S3-compatible API. Buckets are private; the browser only
  ever gets short-lived presigned URLs.
- `local`: development/test only. Files live under STORAGE_LOCAL_DIR, and "presigned" URLs
  are HMAC-signed API URLs served by `local_storage_router`. Settings refuse it in production.

Only web copies, ZIPs and documents live here. Photo originals go straight to the studio's Google
Drive (ADR 0018) and are never stored in R2.
"""

import asyncio
import re
import shutil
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
