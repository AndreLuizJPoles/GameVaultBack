from datetime import datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.library import LibraryStatus
from app.repositories.achievements import AchievementRepository
from app.repositories.stats import StatsRepository
from app.schemas.stats import AchievementDefinitionOut, AchievementsResponse

ACHIEVEMENT_DEFINITIONS: list[dict[str, str]] = [
    {
        "key": "first_rating",
        "title": "Primeira nota",
        "description": "Avalie seu primeiro jogo",
    },
    {
        "key": "first_review",
        "title": "Primeira review",
        "description": "Publique sua primeira review",
    },
    {
        "key": "first_list",
        "title": "Primeira lista",
        "description": "Crie sua primeira lista",
    },
    {
        "key": "library_10",
        "title": "Biblioteca 10",
        "description": "Tenha 10 jogos na biblioteca",
    },
    {
        "key": "library_50",
        "title": "Biblioteca 50",
        "description": "Tenha 50 jogos na biblioteca",
    },
    {
        "key": "ratings_10",
        "title": "10 avaliações",
        "description": "Avalie 10 jogos diferentes",
    },
    {
        "key": "social_first_follow",
        "title": "Primeiro follow",
        "description": "Siga outro usuário pela primeira vez",
    },
    {
        "key": "hours_100",
        "title": "100 horas",
        "description": "Some 100 horas jogadas na biblioteca",
    },
    {
        "key": "finished_5",
        "title": "5 finalizados",
        "description": "Marque 5 jogos como finished ou completed_100",
    },
]


def _format_unlocked_at(value: datetime | None) -> str | None:
    if value is None:
        return None
    return value.isoformat()


class AchievementService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.achievements = AchievementRepository(session)
        self.stats = StatsRepository(session)

    async def _unlocked_keys(self, user_id: UUID) -> dict[str, bool]:
        library_total = await self.stats.library_total(user_id)
        ratings_count, _ = await self.stats.ratings_summary_for_user(user_id)
        reviews_count = await self.stats.reviews_count(user_id)
        lists_count = await self.stats.lists_count(user_id)
        following_count = await self.stats.following_count(user_id)
        hours = await self.stats.hours_played_sum(user_id)
        by_status = await self.stats.library_counts_by_status(user_id)
        finished = by_status.get(LibraryStatus.finished.value, 0) + by_status.get(
            LibraryStatus.completed_100.value, 0
        )

        return {
            "first_rating": ratings_count >= 1,
            "first_review": reviews_count >= 1,
            "first_list": lists_count >= 1,
            "library_10": library_total >= 10,
            "library_50": library_total >= 50,
            "ratings_10": ratings_count >= 10,
            "social_first_follow": following_count >= 1,
            "hours_100": hours >= 100,
            "finished_5": finished >= 5,
        }

    async def list_for_user(self, *, user_id: UUID) -> AchievementsResponse:
        unlocked_map = await self._unlocked_keys(user_id)
        persisted = {row.achievement_key: row for row in await self.achievements.list_for_user(user_id)}

        results: list[AchievementDefinitionOut] = []
        for definition in ACHIEVEMENT_DEFINITIONS:
            key = definition["key"]
            is_unlocked = bool(unlocked_map.get(key, False))
            unlocked_at = None
            if is_unlocked:
                row = persisted.get(key)
                if row is None:
                    row = await self.achievements.unlock(user_id=user_id, achievement_key=key)
                    persisted[key] = row
                unlocked_at = _format_unlocked_at(row.unlocked_at)
            results.append(
                AchievementDefinitionOut(
                    key=key,
                    title=definition["title"],
                    description=definition["description"],
                    unlocked=is_unlocked,
                    unlocked_at=unlocked_at,
                )
            )
        return AchievementsResponse(results=results)
