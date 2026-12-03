from uuid import UUID

import jwt
from fastapi import Cookie, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import decode_token
from app.db.redis import redis_dependency
from app.db.session import get_db
from app.schemas.user import UserOut
from app.services.auth import AuthService


async def get_current_user(
    access_token: str | None = Cookie(default=None, alias="access_token"),
    db: AsyncSession = Depends(get_db),
) -> UserOut:
    if not access_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    try:
        payload = decode_token(access_token, expected_type="access")
        user_id = UUID(payload["sub"])
    except (jwt.PyJWTError, ValueError, KeyError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid access token")

    service = AuthService(db)
    return await service.me(user_id)


async def get_optional_current_user(
    access_token: str | None = Cookie(default=None, alias="access_token"),
    db: AsyncSession = Depends(get_db),
) -> UserOut | None:
    if not access_token:
        return None
    try:
        payload = decode_token(access_token, expected_type="access")
        user_id = UUID(payload["sub"])
    except (jwt.PyJWTError, ValueError, KeyError):
        return None

    service = AuthService(db)
    try:
        return await service.me(user_id)
    except HTTPException:
        return None


__all__ = [
    "get_db",
    "redis_dependency",
    "get_current_user",
    "get_optional_current_user",
    "get_settings",
]
