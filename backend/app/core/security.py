"""Password hashing, random tokens, OTP codes and HMAC helpers."""

import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

_hasher = PasswordHasher()  # Argon2id with library defaults (RFC 9106 low-memory profile)
# Used to spend the same time verifying when an account doesn't exist (timing-safe login).
_DUMMY_HASH = _hasher.hash("timing-equaliser-not-a-real-password")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str | None, password: str) -> bool:
    try:
        return _hasher.verify(password_hash or _DUMMY_HASH, password) and password_hash is not None
    except VerifyMismatchError, VerificationError, InvalidHashError:
        return False


def password_needs_rehash(password_hash: str) -> bool:
    return _hasher.check_needs_rehash(password_hash)


def new_token() -> str:
    """256-bit URL-safe random token."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """Tokens are stored only as SHA-256 hashes. With 256 bits of entropy, no salt is needed."""
    return hashlib.sha256(token.encode()).hexdigest()


def new_otp() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def hmac_digest(secret: str, message: str) -> str:
    return (
        base64.urlsafe_b64encode(hmac.new(secret.encode(), message.encode(), hashlib.sha256).digest())
        .decode()
        .rstrip("=")
    )


def constant_time_equals(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode(), b.encode())


def sign_payload(secret: str, payload: dict[str, Any], ttl_seconds: int) -> str:
    """Compact signed, expiring token `base64(json).signature`.

    Used for the OAuth state cookie and local-storage URLs.
    """
    body = dict(payload, exp=int(time.time()) + ttl_seconds)
    encoded = base64.urlsafe_b64encode(json.dumps(body, separators=(",", ":")).encode()).decode().rstrip("=")
    return f"{encoded}.{hmac_digest(secret, encoded)}"


def verify_signed_payload(secret: str, token: str) -> dict[str, Any] | None:
    try:
        encoded, signature = token.rsplit(".", 1)
    except ValueError:
        return None
    if not constant_time_equals(signature, hmac_digest(secret, encoded)):
        return None
    try:
        padded = encoded + "=" * (-len(encoded) % 4)
        payload: dict[str, Any] = json.loads(base64.urlsafe_b64decode(padded))
    except ValueError, json.JSONDecodeError:
        return None
    if int(payload.get("exp", 0)) < int(time.time()):
        return None
    return payload
