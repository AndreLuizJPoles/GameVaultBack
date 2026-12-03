from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.privacy import is_profile_public, merge_privacy_settings
from app.repositories.stats import StatsRepository
from app.repositories.user import UserRepository
from app.schemas.stats import GenreBreakdownItem, UserStatsOut


class StatsService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.stats = StatsRepository(session)
        self.users = UserRepository(session)

    async def _build_stats(self, user_id: UUID) -> UserStatsOut:
        library_by_status = await self.stats.library_counts_by_status(user_id)
        library_total = await self.stats.library_total(user_id)
        ratings_count, ratings_average = await self.stats.ratings_summary_for_user(user_id)
        reviews_count = await self.stats.reviews_count(user_id)
        lists_count = await self.stats.lists_count(user_id)
        followers_count = await self.stats.followers_count(user_id)
        following_count = await self.stats.following_count(user_id)
        hours_played_sum = await self.stats.hours_played_sum(user_id)
        genre_rows = await self.stats.genre_breakdown(user_id)

        return UserStatsOut(
            library_by_status=library_by_status,
            library_total=library_total,
            ratings_count=ratings_count,
            ratings_average=ratings_average,
            reviews_count=reviews_count,
            lists_count=lists_count,
            followers_count=followers_count,
            following_count=following_count,
            hours_played_sum=hours_played_sum,
            genre_breakdown=[
                GenreBreakdownItem(name=name, slug=slug, count=count)
                for name, slug, count in genre_rows
            ],
        )

    async def get_my_stats(self, *, user_id: UUID) -> UserStatsOut:
        return await self._build_stats(user_id)

    async def get_public_stats(
        self,
        *,
        username: str,
        viewer_id: UUID | None = None,
    ) -> UserStatsOut:
        user = await self.users.get_by_username(username)
        if user is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

        privacy = merge_privacy_settings(user.profile.privacy_settings if user.profile else None)
        is_owner = viewer_id is not None and viewer_id == user.id
        if not is_owner and not is_profile_public(privacy):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

        return await self._build_stats(user.id)
