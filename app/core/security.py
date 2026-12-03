from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from app.core.config import get_settings

password_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return password_hasher.verify(password_hash, password)
    except VerifyMismatchError:
        return False


def _encode_token(payload: dict[str, Any], expires_delta: timedelta) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    data = {
        **payload,
        "iat": now,
        "exp": now + expires_delta,
        "jti": str(uuid4()),
    }
    return jwt.encode(data, settings.secret_key, algorithm="HS256")


def create_access_token(*, subject: str, extra: dict[str, Any] | None = None) -> str:
    settings = get_settings()
    payload = {"sub": subject, "type": "access"}
    if extra:
        payload.update(extra)
    return _encode_token(
        payload,
        timedelta(minutes=settings.access_token_expire_minutes),
    )


def create_refresh_token(*, subject: str) -> str:
    settings = get_settings()
    return _encode_token(
        {"sub": subject, "type": "refresh"},
        timedelta(days=settings.refresh_token_expire_days),
    )


def create_password_reset_token(*, subject: str) -> str:
    settings = get_settings()
    return _encode_token(
        {"sub": subject, "type": "password_reset"},
        timedelta(minutes=settings.password_reset_expire_minutes),
    )


def create_email_verify_token(*, subject: str) -> str:
    settings = get_settings()
    return _encode_token(
        {"sub": subject, "type": "email_verify"},
        timedelta(hours=settings.email_verify_expire_hours),
    )


def decode_token(token: str, *, expected_type: str | None = None) -> dict[str, Any]:
    settings = get_settings()
    payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
    if expected_type and payload.get("type") != expected_type:
        raise jwt.InvalidTokenError("Invalid token type")
    return payload
