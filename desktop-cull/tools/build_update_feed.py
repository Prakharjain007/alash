"""Create a signed Slate Cull feed from already OS-signed MSI and PKG installers."""

import argparse
import base64
import hashlib
import json
import sys
from pathlib import Path
from urllib.parse import urlsplit

from cryptography.hazmat.primitives.serialization import load_pem_private_key
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cull.updates import MAX_INSTALLER_BYTES, origin, version_key

PLATFORMS = {"windows-x64": ".msi", "macos-arm64": ".pkg", "macos-x64": ".pkg"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True)
    parser.add_argument("--feed", required=True, help="Public HTTPS release feed URL")
    parser.add_argument("--key", required=True, type=Path, help="Ed25519 private PEM from the release vault")
    parser.add_argument("--installer", nargs=3, metavar=("PLATFORM", "FILE", "HTTPS_URL"), action="append", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    version_key(args.version)
    host = origin(args.feed)
    private = load_pem_private_key(args.key.read_bytes(), password=None)
    if not isinstance(private, Ed25519PrivateKey):
        parser.error("The feed signing key must be Ed25519.")
    files = {}
    for platform, filename, url in args.installer:
        path = Path(filename)
        suffix = PLATFORMS.get(platform)
        if not suffix or platform in files or path.suffix.lower() != suffix:
            parser.error("Supply one MSI or PKG per platform.")
        if origin(url) != host or not urlsplit(url).path.lower().endswith(suffix):
            parser.error("Installers must use the feed's HTTPS origin and the platform file extension.")
        size = path.stat().st_size
        if not 0 < size <= MAX_INSTALLER_BYTES:
            parser.error("Installer size is outside the supported range.")
        with path.open("rb") as handle:
            digest = hashlib.file_digest(handle, "sha256").hexdigest()
        files[platform] = {"url": url, "size": size, "sha256": digest}
    payload = json.dumps({"version": args.version, "installers": files}, sort_keys=True).encode()
    envelope = {"payload": base64.b64encode(payload).decode(), "signature": base64.b64encode(private.sign(payload)).decode()}
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(envelope, output)


if __name__ == "__main__":
    main()
