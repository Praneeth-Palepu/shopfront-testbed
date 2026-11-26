"""Password hashing and the signed session cookie."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from typing import Any

from itsdangerous import BadSignature, URLSafeSerializer

_ITERATIONS = 120_000


def hash_password(password: str) -> str:
    """Return 'salt$hash' using PBKDF2-HMAC-SHA256."""
    salt = secrets.token_hex(8)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), _ITERATIONS)
    return f"{salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        salt, expected = stored.split("$", 1)
    except ValueError:
        return False
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), _ITERATIONS)
    return hmac.compare_digest(digest.hex(), expected)


class SessionCodec:
    """Encode and decode the small session dictionary stored in a signed cookie."""

    def __init__(self, secret_key: str) -> None:
        self._serializer = URLSafeSerializer(secret_key, salt="shopfront-session")

    def encode(self, data: dict[str, Any]) -> str:
        return str(self._serializer.dumps(data))

    def decode(self, token: str | None) -> dict[str, Any]:
        if not token:
            return {}
        try:
            data = self._serializer.loads(token)
        except BadSignature:
            return {}
        return data if isinstance(data, dict) else {}
