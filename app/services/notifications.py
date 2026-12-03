from typing import Any
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.social import NotificationRepository
from app.schemas.social import (
    NotificationListResponse,
    NotificationOut,
    UnreadCountOut,
)
from app.services.public_users import PublicUserLookup


class NotificationService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.notifications = NotificationRepository(session)
        self.public_users = PublicUserLookup(session)

    async def create_if_needed(
        self,
        *,
        recipient_id: UUID,
        actor_id: UUID | None,
        type: str,
        payload: dict[str, Any] | None = None,
    ) -> None:
        if actor_id is not None and actor_id == recipient_id:
            return
        await self.notifications.create(
            recipient_id=recipient_id,
            actor_id=actor_id,
            type=type,
            payload=payload,
        )

    async def _to_out(self, notification) -> NotificationOut:
        actor = None
        if notification.actor_id is not None:
            actor = await self.public_users.brief(notification.actor_id)
        return NotificationOut(
            id=notification.id,
            type=notification.type,
            actor_id=notification.actor_id,
            actor=actor,
            payload=notification.payload or {},
            read_at=notification.read_at,
            created_at=notification.created_at,
        )

    async def list_notifications(
        self,
        *,
        user_id: UUID,
        page: int = 1,
        page_size: int = 20,
    ) -> NotificationListResponse:
        page_size = min(max(page_size, 1), 50)
        rows, total = await self.notifications.list_for_user(
            recipient_id=user_id,
            page=page,
            page_size=page_size,
        )
        results = [await self._to_out(row) for row in rows]
        return NotificationListResponse(
            count=total,
            page=page,
            page_size=page_size,
            results=results,
        )

    async def unread_count(self, *, user_id: UUID) -> UnreadCountOut:
        count = await self.notifications.unread_count(user_id)
        return UnreadCountOut(count=count)

    async def read_all(self, *, user_id: UUID) -> UnreadCountOut:
        await self.notifications.mark_all_read(user_id)
        return UnreadCountOut(count=0)

    async def mark_read(self, *, notification_id: UUID, user_id: UUID) -> NotificationOut:
        notification = await self.notifications.get_by_id(notification_id)
        if notification is None or notification.recipient_id != user_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
        notification = await self.notifications.mark_read(notification)
        return await self._to_out(notification)
