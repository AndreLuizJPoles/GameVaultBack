from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.repositories.user import UserRepository
from app.schemas.user import PublicUserBrief


def user_to_brief(user: User | None) -> PublicUserBrief | None:
    if user is None:
        return None
    profile = user.profile
    return PublicUserBrief(
        id=user.id,
        username=user.username,
        display_name=profile.display_name if profile else None,
        avatar_url=profile.avatar_url if profile else None,
    )


class PublicUserLookup:
    def __init__(self, session: AsyncSession) -> None:
        self.users = UserRepository(session)
        self._cache: dict[UUID, PublicUserBrief | None] = {}

    async def brief(self, user_id: UUID) -> PublicUserBrief | None:
        if user_id in self._cache:
            return self._cache[user_id]
        user = await self.users.get_by_id(user_id)
        brief = user_to_brief(user)
        self._cache[user_id] = brief
        return brief

    async def briefs(self, user_ids: list[UUID]) -> dict[UUID, PublicUserBrief]:
        missing = [uid for uid in user_ids if uid not in self._cache]
        if missing:
            users = await self.users.get_by_ids(missing)
            by_id = {user.id: user for user in users}
            for uid in missing:
                brief = user_to_brief(by_id.get(uid))
                self._cache[uid] = brief
        return {
            uid: brief
            for uid, brief in self._cache.items()
            if uid in user_ids and brief is not None
        }
