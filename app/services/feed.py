from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.social import ActivityFeedRepository, FollowRepository
from app.schemas.social import ActivityEventOut, FeedListResponse
from app.services.public_users import PublicUserLookup


class FeedService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.follows = FollowRepository(session)
        self.feed = ActivityFeedRepository(session)
        self.public_users = PublicUserLookup(session)

    async def get_feed(
        self,
        *,
        user_id: UUID,
        page: int = 1,
        page_size: int = 20,
    ) -> FeedListResponse:
        page_size = min(max(page_size, 1), 50)
        following_ids = await self.follows.list_following_ids(user_id)
        actor_ids = list({*following_ids, user_id})
        events, total = await self.feed.list_feed(
            actor_ids=actor_ids,
            page=page,
            page_size=page_size,
        )
        briefs = await self.public_users.briefs([event.user_id for event in events])
        results = [
            ActivityEventOut(
                id=event.id,
                type=event.event_type,
                actor_id=event.user_id,
                actor=briefs.get(event.user_id),
                entity_type=event.entity_type,
                entity_id=event.entity_id,
                payload=event.payload or {},
                created_at=event.created_at,
            )
            for event in events
        ]
        return FeedListResponse(count=total, page=page, page_size=page_size, results=results)
