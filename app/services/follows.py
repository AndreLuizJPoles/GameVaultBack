from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.privacy import can_view_section, merge_privacy_settings
from app.models.content import ActivityEventType
from app.models.social import NotificationType
from app.repositories.content import ActivityRepository
from app.repositories.social import FollowRepository
from app.repositories.user import UserRepository
from app.schemas.social import FollowListResponse, FollowStatusOut, FollowUserOut
from app.services.notifications import NotificationService
from app.services.public_users import user_to_brief


class FollowService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.follows = FollowRepository(session)
        self.users = UserRepository(session)
        self.activity = ActivityRepository(session)
        self.notifications = NotificationService(session)

    async def _require_user_by_username(self, username: str):
        user = await self.users.get_by_username(username)
        if user is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
        return user

    def _to_follow_user(self, user) -> FollowUserOut:
        brief = user_to_brief(user)
        assert brief is not None
        return FollowUserOut(
            id=brief.id,
            username=brief.username,
            display_name=brief.display_name,
            avatar_url=brief.avatar_url,
        )

    async def follow(self, *, follower_id: UUID, username: str) -> FollowStatusOut:
        target = await self._require_user_by_username(username)
        if target.id == follower_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot follow yourself",
            )

        existing = await self.follows.get(follower_id=follower_id, following_id=target.id)
        if existing is None:
            await self.follows.create(follower_id=follower_id, following_id=target.id)
            await self.activity.create(
                user_id=follower_id,
                event_type=ActivityEventType.follow.value,
                entity_type="user",
                entity_id=target.id,
                payload={"following_id": str(target.id), "following_username": target.username},
            )
            await self.notifications.create_if_needed(
                recipient_id=target.id,
                actor_id=follower_id,
                type=NotificationType.follow.value,
                payload={"following_id": str(target.id)},
            )
        return FollowStatusOut(following=True)

    async def unfollow(self, *, follower_id: UUID, username: str) -> None:
        target = await self._require_user_by_username(username)
        if target.id == follower_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot unfollow yourself",
            )
        await self.follows.delete(follower_id=follower_id, following_id=target.id)

    async def status(self, *, follower_id: UUID, username: str) -> FollowStatusOut:
        target = await self._require_user_by_username(username)
        following = await self.follows.is_following(
            follower_id=follower_id,
            following_id=target.id,
        )
        return FollowStatusOut(following=following)

    async def _ensure_followers_visible(self, *, target, viewer_id: UUID | None) -> None:
        privacy = merge_privacy_settings(
            target.profile.privacy_settings if target.profile else None
        )
        is_owner = viewer_id is not None and viewer_id == target.id
        if not can_view_section(privacy=privacy, section="followers", is_owner=is_owner):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    async def list_followers(
        self,
        *,
        username: str,
        viewer_id: UUID | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> FollowListResponse:
        target = await self._require_user_by_username(username)
        await self._ensure_followers_visible(target=target, viewer_id=viewer_id)
        page_size = min(max(page_size, 1), 50)
        users, total = await self.follows.list_followers(
            user_id=target.id,
            page=page,
            page_size=page_size,
        )
        return FollowListResponse(
            count=total,
            page=page,
            page_size=page_size,
            results=[self._to_follow_user(user) for user in users],
        )

    async def list_following(
        self,
        *,
        username: str,
        viewer_id: UUID | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> FollowListResponse:
        target = await self._require_user_by_username(username)
        await self._ensure_followers_visible(target=target, viewer_id=viewer_id)
        page_size = min(max(page_size, 1), 50)
        users, total = await self.follows.list_following(
            user_id=target.id,
            page=page,
            page_size=page_size,
        )
        return FollowListResponse(
            count=total,
            page=page,
            page_size=page_size,
            results=[self._to_follow_user(user) for user in users],
        )
