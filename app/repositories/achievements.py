from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.achievements import UserAchievement


class AchievementRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_for_user(self, user_id: UUID) -> list[UserAchievement]:
        result = await self.session.execute(
            select(UserAchievement).where(UserAchievement.user_id == user_id)
        )
        return list(result.scalars().all())

    async def unlock(self, *, user_id: UUID, achievement_key: str) -> UserAchievement:
        existing = await self.session.execute(
            select(UserAchievement).where(
                UserAchievement.user_id == user_id,
                UserAchievement.achievement_key == achievement_key,
            )
        )
        row = existing.scalar_one_or_none()
        if row is not None:
            return row
        row = UserAchievement(
            user_id=user_id,
            achievement_key=achievement_key,
            unlocked_at=datetime.now(UTC),
        )
        self.session.add(row)
        await self.session.flush()
        return row
