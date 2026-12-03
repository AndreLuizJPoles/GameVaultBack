from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.privacy import DEFAULT_PRIVACY_SETTINGS, merge_privacy_settings
from app.models.user import User, UserProfile


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, user_id: UUID) -> User | None:
        result = await self.session.execute(
            select(User)
            .options(selectinload(User.profile))
            .where(User.id == user_id, User.deleted_at.is_(None))
        )
        return result.scalar_one_or_none()

    async def get_by_ids(self, user_ids: list[UUID]) -> list[User]:
        if not user_ids:
            return []
        result = await self.session.execute(
            select(User)
            .options(selectinload(User.profile))
            .where(User.id.in_(user_ids), User.deleted_at.is_(None))
        )
        return list(result.scalars().all())

    async def get_by_email(self, email: str) -> User | None:
        result = await self.session.execute(
            select(User)
            .options(selectinload(User.profile))
            .where(User.email == email.lower(), User.deleted_at.is_(None))
        )
        return result.scalar_one_or_none()

    async def get_by_username(self, username: str) -> User | None:
        result = await self.session.execute(
            select(User)
            .options(selectinload(User.profile))
            .where(User.username == username.lower(), User.deleted_at.is_(None))
        )
        return result.scalar_one_or_none()

    async def get_by_email_or_username(self, value: str) -> User | None:
        lowered = value.lower()
        result = await self.session.execute(
            select(User)
            .options(selectinload(User.profile))
            .where(
                User.deleted_at.is_(None),
                or_(User.email == lowered, User.username == lowered),
            )
        )
        return result.scalar_one_or_none()

    async def create(
        self,
        *,
        email: str,
        username: str,
        password_hash: str,
        display_name: str | None = None,
    ) -> User:
        user = User(
            email=email.lower(),
            username=username.lower(),
            password_hash=password_hash,
            profile=UserProfile(
                display_name=display_name or username,
                social_links={},
                privacy_settings=dict(DEFAULT_PRIVACY_SETTINGS),
            ),
        )
        self.session.add(user)
        await self.session.flush()
        await self.session.refresh(user)
        return user

    async def soft_delete(self, user: User) -> User:
        user.deleted_at = datetime.now(UTC)
        user.is_active = False
        await self.session.flush()
        return user

    async def update_profile(
        self,
        user: User,
        *,
        display_name: str | None = None,
        bio: str | None = None,
        accent_color: str | None = None,
        social_links: dict[str, Any] | None = None,
        privacy_settings: dict[str, Any] | None = None,
        update_display_name: bool = False,
        update_bio: bool = False,
        update_accent_color: bool = False,
    ) -> User:
        if user.profile is None:
            user.profile = UserProfile(
                user_id=user.id,
                social_links={},
                privacy_settings=dict(DEFAULT_PRIVACY_SETTINGS),
            )
            self.session.add(user.profile)

        if update_display_name:
            user.profile.display_name = display_name
        if update_bio:
            user.profile.bio = bio
        if update_accent_color:
            user.profile.accent_color = accent_color
        if social_links is not None:
            user.profile.social_links = social_links
        if privacy_settings is not None:
            user.profile.privacy_settings = merge_privacy_settings(privacy_settings)

        await self.session.flush()
        return await self.get_by_id(user.id)  # type: ignore[return-value]
