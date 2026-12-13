"""Release checks and staged installers authenticated by a bundled public key."""

from __future__ import annotations

import base64
from dataclasses import dataclass
import hashlib
import json
import platform
import re
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

CONFIG = Path(__file__).resolve().parents[1] / "slate-update.json"
MAX_INSTALLER_BYTES = 2 * 1024 ** 3
_VERSION = re.compile(r"(?:0|[1-9][0-9]{0,5})(?:\.(?:0|[1-9][0-9]{0,5})){2}")


@dataclass(frozen=True)
class Config:
    version: str
    feed: str
    public_key: bytes


@dataclass(frozen=True)
class Offer:
    version: str
    url: str
    size: int
    sha256: str
    extension: str


def version_key(value: str) -> tuple[int, ...]:
    if not isinstance(value, str) or not _VERSION.fullmatch(value):
        raise ValueError("Release version must contain three numeric parts.")
    return tuple(map(int, value.split(".")))


def origin(url: str) -> tuple[str, int]:
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname or parts.username or parts.password or parts.fragment:
        raise ValueError("The release server must use HTTPS.")
    return parts.hostname, parts.port or 443


def load_config(path: Path = CONFIG) -> Config | None:
    if not path.is_file():
        return None
    values = json.loads(path.read_bytes())
    version_key(values["version"])
    origin(values["feed"])
    key = base64.b64decode(values["public_key"], validate=True)
    Ed25519PublicKey.from_public_bytes(key)
    return Config(values["version"], values["feed"], key)


def target() -> tuple[str, str] | None:
    system, machine = platform.system(), platform.machine().lower()
    return {
        ("Windows", "amd64"): ("windows-x64", ".msi"),
        ("Windows", "x86_64"): ("windows-x64", ".msi"),
        ("Darwin", "arm64"): ("macos-arm64", ".pkg"),
        ("Darwin", "x86_64"): ("macos-x64", ".pkg"),
    }.get((system, machine))


def _request(url, release_origin):
    class ReleaseRedirect(HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            if origin(newurl) != release_origin:
                raise ValueError("Release download redirected outside the release server.")
            return super().redirect_request(req, fp, code, msg, headers, newurl)

    if origin(url) != release_origin:
        raise ValueError("The installer must be on the configured release server.")
    return build_opener(ReleaseRedirect()).open(Request(url, headers={"User-Agent": "Slate-Cull/update"}), timeout=15)


def verify_manifest(config: Config, response: bytes, system: tuple[str, str]) -> Offer | None:
    envelope = json.loads(response)
    payload = base64.b64decode(envelope["payload"], validate=True)
    signature = base64.b64decode(envelope["signature"], validate=True)
    try:
        Ed25519PublicKey.from_public_bytes(config.public_key).verify(signature, payload)
    except InvalidSignature as exc:
        raise ValueError("The release notice failed signature verification.") from exc
    values = json.loads(payload)
    version = values["version"]
    if version_key(version) <= version_key(config.version):
        return None
    os_name, extension = system
    entry = values["installers"].get(os_name)
    if entry is None:
        return None
    url, size, digest = entry["url"], entry["size"], entry["sha256"]
    if origin(url) != origin(config.feed) or not urlsplit(url).path.lower().endswith(extension):
        raise ValueError("The installer URL does not match the release server or platform.")
    if type(size) is not int or not 0 < size <= MAX_INSTALLER_BYTES or not re.fullmatch("[0-9a-f]{64}", digest):
        raise ValueError("Invalid installer size or checksum.")
    return Offer(version, url, size, digest, extension)


def check(config: Config) -> Offer | None:
    system = target()
    if system is None:
        return None
    with _request(config.feed, origin(config.feed)) as response:
        data = response.read(65537)
    if len(data) > 65536:
        raise ValueError("The release notice is too large.")
    return verify_manifest(config, data, system)


def stage(config: Config, offer: Offer, directory: Path, progress=None) -> Path:
    name = directory / ("Slate-Cull-" + offer.version + offer.extension)
    digest = hashlib.sha256()
    downloaded = 0
    deadline = time.monotonic() + 900
    part = None
    try:
        with _request(offer.url, origin(config.feed)) as response, tempfile.NamedTemporaryFile(
                dir=directory, suffix=".partial", delete=False) as output:
            part = Path(output.name)
            while chunk := response.read(1 << 20):
                downloaded += len(chunk)
                if downloaded > offer.size or time.monotonic() > deadline:
                    raise ValueError("The installer exceeded its download limit.")
                output.write(chunk)
                digest.update(chunk)
                if progress:
                    progress(downloaded)
        if downloaded != offer.size or digest.hexdigest() != offer.sha256:
            raise ValueError("The downloaded installer failed integrity verification.")
        part.replace(name)
        return name
    finally:
        if part is not None:
            part.unlink(missing_ok=True)
