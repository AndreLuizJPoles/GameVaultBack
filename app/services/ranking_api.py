from decimal import Decimal
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.content import RankingRepository
from app.repositories.game import GameRepository
from app.schemas.content import RankingItem, RankingListResponse
from app.services.games import game_to_list_item
from app.services.rankings import BAYESIAN_M, bayesian_score


class RankingService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.rankings = RankingRepository(session)
        self.games = GameRepository(session)

    async def global_rankings(
        self,
        *,
        genre: str | None = None,
        platform: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> RankingListResponse:
        page_size = min(max(page_size, 1), 50)
        page = max(page, 1)
        global_mean = await self.rankings.global_mean()
        if global_mean is None:
            return RankingListResponse(
                count=0,
                page=page,
                page_size=page_size,
                m=BAYESIAN_M,
                global_mean=None,
                results=[],
            )

        aggregates = await self.rankings.all_game_rating_aggregates(
            genre_slug=genre,
            platform_slug=platform,
        )
        scored: list[tuple[UUID, int, Decimal, Decimal]] = []
        for game_id, count, average in aggregates:
            score = bayesian_score(
                rating_count=count,
                rating_average=average,
                global_mean=global_mean,
                m=BAYESIAN_M,
            )
            scored.append((game_id, count, average, score))

        scored.sort(key=lambda row: (row[3], row[1]), reverse=True)
        total = len(scored)
        start = (page - 1) * page_size
        page_rows = scored[start : start + page_size]

        results: list[RankingItem] = []
        for offset, (game_id, count, average, score) in enumerate(page_rows):
            game = await self.games.get_by_id(game_id)
            results.append(
                RankingItem(
                    game_id=game_id,
                    game=game_to_list_item(game) if game is not None else None,
                    rating_count=count,
                    rating_average=average.quantize(Decimal("0.1")),
                    bayesian_score=score,
                    rank=start + offset + 1,
                )
            )

        return RankingListResponse(
            count=total,
            page=page,
            page_size=page_size,
            m=BAYESIAN_M,
            global_mean=global_mean.quantize(Decimal("0.1")),
            results=results,
        )

    async def my_rankings(
        self,
        *,
        user_id: UUID,
        page: int = 1,
        page_size: int = 20,
    ) -> RankingListResponse:
        page_size = min(max(page_size, 1), 50)
        page = max(page, 1)
        ratings, total = await self.rankings.user_top_ratings(
            user_id=user_id,
            page=page,
            page_size=page_size,
        )
        results: list[RankingItem] = []
        for offset, rating in enumerate(ratings):
            results.append(
                RankingItem(
                    game_id=rating.game_id,
                    game=game_to_list_item(rating.game) if rating.game is not None else None,
                    rating_count=1,
                    rating_average=Decimal(str(rating.score)).quantize(Decimal("0.1")),
                    bayesian_score=Decimal(str(rating.score)).quantize(Decimal("0.0001")),
                    rank=(page - 1) * page_size + offset + 1,
                )
            )
        return RankingListResponse(
            count=total,
            page=page,
            page_size=page_size,
            m=BAYESIAN_M,
            global_mean=None,
            results=results,
        )
