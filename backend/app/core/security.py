"""Password hashing and JWT authentication helpers.

Passwords use PBKDF2-HMAC-SHA256 with a per-user salt (stdlib only, no
native build requirements). Tokens are signed JWTs carrying the user id and
role; every endpoint re-checks the role against the database.
"""

import datetime as dt
import hashlib
import hmac
import os
from typing import Any

import jwt

from app.core.config import get_settings

PBKDF2_ITERATIONS = 240_000
_RUNTIME_SECRET: str | None = None


def signing_secret() -> str:
    """Return the configured JWT secret or an ephemeral per-process fallback.

    A committed/default signing key is never used. Operators must set
    JWT_SECRET for production so tokens remain valid across restarts and
    instances. Without it, this process generates an ephemeral secret and
    logs a warning; existing tokens will not survive a restart.
    """

    global _RUNTIME_SECRET
    settings = get_settings()
    if settings.jwt_secret:
        return settings.jwt_secret
    if _RUNTIME_SECRET is None:
        _RUNTIME_SECRET = os.urandom(32).hex()
        print(
            "WARNING: JWT_SECRET is not set. Generated an ephemeral signing key; "
            "set JWT_SECRET in production and restart to invalidate existing tokens.",
            flush=True,
        )
    return _RUNTIME_SECRET


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, hashed: str) -> bool:
    try:
        algorithm, iterations, salt_hex, digest_hex = hashed.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            bytes.fromhex(salt_hex),
            int(iterations),
        )
        return hmac.compare_digest(digest.hex(), digest_hex)
    except (ValueError, TypeError):
        return False


def create_access_token(user_id: str, role: str) -> str:
    settings = get_settings()
    expire = dt.datetime.now(dt.timezone.utc) + dt.timedelta(
        minutes=settings.access_token_expire_minutes
    )
    payload = {"sub": user_id, "role": role, "type": "access", "exp": expire}
    return jwt.encode(payload, signing_secret(), algorithm=settings.jwt_algorithm)


def decode_token(token: str) -> dict[str, Any]:
    settings = get_settings()
    return jwt.decode(token, signing_secret(), algorithms=[settings.jwt_algorithm])