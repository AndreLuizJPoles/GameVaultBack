from datetime import UTC, datetime
from uuid import UUID

import jwt
from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import (
    create_access_token,
    create_email_verify_token,
    create_password_reset_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.core.privacy import merge_privacy_settings
from app.models.user import User
from app.repositories.user import UserRepository
from app.schemas.auth import LoginRequest, RegisterRequest
from app.schemas.user import PrivacySettings, ProfileOut, UserOut
from app.services.email import send_password_reset_email, send_verification_email


def serialize_user(user: User) -> UserOut:
    profile = None
    if user.profile is not None:
        privacy = merge_privacy_settings(user.profile.privacy_settings)
        profile = ProfileOut(
            display_name=user.profile.display_name,
            bio=user.profile.bio,
            avatar_url=user.profile.avatar_url,
            banner_url=user.profile.banner_url,
            accent_color=user.profile.accent_color,
            social_links=user.profile.social_links or {},
            privacy_settings=PrivacySettings(**privacy),
        )
    return UserOut(
        id=user.id,
        email=user.email,
        username=user.username,
        is_active=user.is_active,
        profile=profile,
    )


class AuthService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.users = UserRepository(session)

    async def register(self, payload: RegisterRequest) -> tuple[UserOut, str, str]:
        if await self.users.get_by_email(payload.email):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
        if await self.users.get_by_username(payload.username):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username already taken")

        user = await self.users.create(
            email=payload.email,
            username=payload.username,
            password_hash=hash_password(payload.password),
            display_name=payload.display_name,
        )
        verify_token = create_email_verify_token(subject=str(user.id))
        await send_verification_email(to=user.email, token=verify_token)

        access = create_access_token(subject=str(user.id))
        refresh = create_refresh_token(subject=str(user.id))
        return serialize_user(user), access, refresh

    async def login(self, payload: LoginRequest) -> tuple[UserOut, str, str]:
        user = await self.users.get_by_email_or_username(payload.email_or_username)
        if user is None or not verify_password(payload.password, user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid credentials",
            )
        if not user.is_active:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is inactive")

        access = create_access_token(subject=str(user.id))
        refresh = create_refresh_token(subject=str(user.id))
        return serialize_user(user), access, refresh

    async def refresh(self, refresh_token: str | None) -> tuple[UserOut, str, str]:
        if not refresh_token:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing refresh token")
        try:
            payload = decode_token(refresh_token, expected_type="refresh")
            user_id = UUID(payload["sub"])
        except (jwt.PyJWTError, ValueError, KeyError):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")

        user = await self.users.get_by_id(user_id)
        if user is None or not user.is_active:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")

        access = create_access_token(subject=str(user.id))
        new_refresh = create_refresh_token(subject=str(user.id))
        return serialize_user(user), access, new_refresh

    async def me(self, user_id: UUID) -> UserOut:
        user = await self.users.get_by_id(user_id)
        if user is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
        return serialize_user(user)

    async def forgot_password(self, email: str) -> None:
        user = await self.users.get_by_email(email)
        if user is None:
            return
        token = create_password_reset_token(subject=str(user.id))
        await send_password_reset_email(to=user.email, token=token)

    async def reset_password(self, *, token: str, new_password: str) -> None:
        try:
            payload = decode_token(token, expected_type="password_reset")
            user_id = UUID(payload["sub"])
        except (jwt.PyJWTError, ValueError, KeyError):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired token")

        user = await self.users.get_by_id(user_id)
        if user is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired token")

        user.password_hash = hash_password(new_password)
        await self.session.flush()

    async def verify_email(self, token: str) -> UserOut:
        try:
            payload = decode_token(token, expected_type="email_verify")
            user_id = UUID(payload["sub"])
        except (jwt.PyJWTError, ValueError, KeyError):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired token")

        user = await self.users.get_by_id(user_id)
        if user is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired token")

        if user.email_verified_at is None:
            user.email_verified_at = datetime.now(UTC)
            await self.session.flush()
        return serialize_user(user)
