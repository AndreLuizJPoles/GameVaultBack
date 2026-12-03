from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.content import ActivityEvent
from app.models.social import Follow, Notification
from app.models.user import User


class FollowRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, *, follower_id: UUID, following_id: UUID) -> Follow | None:
        result = await self.session.execute(
            select(Follow).where(
                Follow.follower_id == follower_id,
                Follow.following_id == following_id,
            )
        )
        return result.scalar_one_or_none()

    async def is_following(self, *, follower_id: UUID, following_id: UUID) -> bool:
        return await self.get(follower_id=follower_id, following_id=following_id) is not None

    async def create(self, *, follower_id: UUID, following_id: UUID) -> Follow:
        follow = Follow(follower_id=follower_id, following_id=following_id)
        self.session.add(follow)
        await self.session.flush()
        return follow

    async def delete(self, *, follower_id: UUID, following_id: UUID) -> bool:
        result = await self.session.execute(
            delete(Follow).where(
                Follow.follower_id == follower_id,
                Follow.following_id == following_id,
            )
        )
        return result.rowcount > 0

    async def count_followers(self, user_id: UUID) -> int:
        result = await self.session.execute(
            select(func.count()).select_from(Follow).where(Follow.following_id == user_id)
        )
        return int(result.scalar_one())

    async def count_following(self, user_id: UUID) -> int:
        result = await self.session.execute(
            select(func.count()).select_from(Follow).where(Follow.follower_id == user_id)
        )
        return int(result.scalar_one())

    async def list_followers(
        self,
        *,
        user_id: UUID,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[User], int]:
        total = await self.count_followers(user_id)
        stmt = (
            select(User)
            .join(Follow, Follow.follower_id == User.id)
            .options(selectinload(User.profile))
            .where(Follow.following_id == user_id, User.deleted_at.is_(None))
            .order_by(Follow.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        users = list((await self.session.execute(stmt)).scalars().all())
        return users, total

    async def list_following(
        self,
        *,
        user_id: UUID,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[User], int]:
        total = await self.count_following(user_id)
        stmt = (
            select(User)
            .join(Follow, Follow.following_id == User.id)
            .options(selectinload(User.profile))
            .where(Follow.follower_id == user_id, User.deleted_at.is_(None))
            .order_by(Follow.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        users = list((await self.session.execute(stmt)).scalars().all())
        return users, total

    async def list_following_ids(self, follower_id: UUID) -> list[UUID]:
        result = await self.session.execute(
            select(Follow.following_id).where(Follow.follower_id == follower_id)
        )
        return list(result.scalars().all())


class NotificationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(
        self,
        *,
        recipient_id: UUID,
        actor_id: UUID | None,
        type: str,
        payload: dict[str, Any] | None = None,
    ) -> Notification:
        notification = Notification(
            recipient_id=recipient_id,
            actor_id=actor_id,
            type=type,
            payload=payload or {},
        )
        self.session.add(notification)
        await self.session.flush()
        return notification

    async def get_by_id(self, notification_id: UUID) -> Notification | None:
        result = await self.session.execute(
            select(Notification).where(Notification.id == notification_id)
        )
        return result.scalar_one_or_none()

    async def list_for_user(
        self,
        *,
        recipient_id: UUID,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Notification], int]:
        filters = [Notification.recipient_id == recipient_id]
        total = int(
            (
                await self.session.execute(
                    select(func.count()).select_from(Notification).where(*filters)
                )
            ).scalar_one()
        )
        stmt = (
            select(Notification)
            .where(*filters)
            .order_by(Notification.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = list((await self.session.execute(stmt)).scalars().all())
        return rows, total

    async def unread_count(self, recipient_id: UUID) -> int:
        result = await self.session.execute(
            select(func.count())
            .select_from(Notification)
            .where(
                Notification.recipient_id == recipient_id,
                Notification.read_at.is_(None),
            )
        )
        return int(result.scalar_one())

    async def mark_read(self, notification: Notification) -> Notification:
        if notification.read_at is None:
            notification.read_at = datetime.now(UTC)
            await self.session.flush()
        return notification

    async def mark_all_read(self, recipient_id: UUID) -> int:
        result = await self.session.execute(
            select(Notification).where(
                Notification.recipient_id == recipient_id,
                Notification.read_at.is_(None),
            )
        )
        rows = list(result.scalars().all())
        now = datetime.now(UTC)
        for row in rows:
            row.read_at = now
        await self.session.flush()
        return len(rows)


class ActivityFeedRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_feed(
        self,
        *,
        actor_ids: list[UUID],
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[ActivityEvent], int]:
        if not actor_ids:
            return [], 0
        filters = [ActivityEvent.user_id.in_(actor_ids)]
        total = int(
            (
                await self.session.execute(
                    select(func.count()).select_from(ActivityEvent).where(*filters)
                )
            ).scalar_one()
        )
        stmt = (
            select(ActivityEvent)
            .where(*filters)
            .order_by(ActivityEvent.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        events = list((await self.session.execute(stmt)).scalars().all())
        return events, total
