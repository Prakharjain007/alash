import base64
import hashlib
import io
import json

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from cull import updates


def test_release_version_target_signature_and_staging(tmp_path, monkeypatch):
    private = Ed25519PrivateKey.generate()
    config = updates.Config("1.4.8", "https://updates.example/cull.json", private.public_key().public_bytes_raw())
    data = b"installer bytes"
    installers = {"windows-x64": {"url": "https://updates.example/Slate.msi", "size": len(data),
                                  "sha256": hashlib.sha256(data).hexdigest()}}
    platform = ("windows-x64", ".msi")

    def envelope(version, signed=True):
        payload = json.dumps({"version": version, "installers": installers}).encode()
        signature = private.sign(payload if signed else b"different bytes")
        return json.dumps({"payload": base64.b64encode(payload).decode(),
                           "signature": base64.b64encode(signature).decode()}).encode()

    assert updates.verify_manifest(config, envelope("1.4.7"), platform) is None
    assert updates.verify_manifest(config, envelope("1.4.9"), ("macos-x64", ".pkg")) is None
    with pytest.raises(ValueError, match="signature"):
        updates.verify_manifest(config, envelope("1.4.9", signed=False), platform)
    offer = updates.verify_manifest(config, envelope("1.10.0"), platform)
    assert offer.version == "1.10.0"
    monkeypatch.setattr(updates, "_request", lambda *_: io.BytesIO(b"installer fake!"))
    with pytest.raises(ValueError):
        updates.stage(config, offer, tmp_path)
    assert not list(tmp_path.iterdir())
    monkeypatch.setattr(updates, "_request", lambda *_: io.BytesIO(data))
    assert updates.stage(config, offer, tmp_path).read_bytes() == data
    installers["windows-x64"]["url"] = "https://elsewhere.example/Slate.msi"
    with pytest.raises(ValueError, match="platform"):
        updates.verify_manifest(config, envelope("1.4.9"), platform)
