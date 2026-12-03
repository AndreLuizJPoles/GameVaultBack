from uuid import UUID

import httpx
import redis.asyncio as redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.game import GameRepository
from app.repositories.stats import StatsRepository
from app.schemas.stats import RecommendationItem, RecommendationsResponse
from app.services.games import game_to_list_item, rawg_result_to_list_item
from app.services.rawg import RawgService


class RecommendationsService:
    def __init__(self, session: AsyncSession, redis_client: redis.Redis) -> None:
        self.session = session
        self.stats = StatsRepository(session)
        self.games = GameRepository(session)
        self.rawg = RawgService(redis_client)

    async def for_user(self, *, user_id: UUID, limit: int = 12) -> RecommendationsResponse:
        owned_ids = await self.stats.user_owned_game_ids(user_id)
        top_genres = await self.stats.top_genre_slugs(user_id, limit=3)
        has_signal = len(owned_ids) >= 1 and len(top_genres) >= 1

        if has_signal:
            local_matches = await self.stats.recommend_local_by_genres(
                genre_slugs=top_genres,
                exclude_game_ids=owned_ids,
                limit=limit,
            )
            if local_matches:
                primary = top_genres[0]
                results = [
                    RecommendationItem(
                        **game_to_list_item(game).model_dump(),
                        reason=f"Porque você curte {primary}",
                    )
                    for game in local_matches
                ]
                return RecommendationsResponse(results=results)

            # Try RAWG by top genre when local catalog is thin.
            try:
                data = await self.rawg.list_games(
                    genres=top_genres[0],
                    ordering="-metacritic",
                    page=1,
                    page_size=limit,
                )
                raw_results = data.get("results") or []
                local_map = await self.games.map_rawg_ids_to_local(
                    [item["id"] for item in raw_results if "id" in item]
                )
                results: list[RecommendationItem] = []
                for item in raw_results:
                    local = local_map.get(item["id"])
                    if local is not None and local.id in owned_ids:
                        continue
                    results.append(
                        RecommendationItem(
                            **rawg_result_to_list_item(
                                item,
                                local_id=local.id if local else None,
                            ).model_dump(),
                            reason=f"Porque você curte {top_genres[0]}",
                        )
                    )
                    if len(results) >= limit:
                        break
                if results:
                    return RecommendationsResponse(results=results)
            except (RuntimeError, httpx.HTTPError):
                pass

        return await self._popular_fallback(exclude_game_ids=owned_ids, limit=limit)

    async def _popular_fallback(
        self,
        *,
        exclude_game_ids: set[UUID],
        limit: int,
    ) -> RecommendationsResponse:
        local = await self.stats.popular_local_games(exclude_game_ids=exclude_game_ids, limit=limit)
        if local:
            return RecommendationsResponse(
                results=[
                    RecommendationItem(
                        **game_to_list_item(game).model_dump(),
                        reason="Em alta",
                    )
                    for game in local
                ]
            )

        try:
            data = await self.rawg.discover_section(ordering="-added", cache_suffix="recs_hot")
            raw_results = (data.get("results") or [])[:limit]
            local_map = await self.games.map_rawg_ids_to_local(
                [item["id"] for item in raw_results if "id" in item]
            )
            return RecommendationsResponse(
                results=[
                    RecommendationItem(
                        **rawg_result_to_list_item(
                            item,
                            local_id=local_map[item["id"]].id if item["id"] in local_map else None,
                        ).model_dump(),
                        reason="Em alta",
                    )
                    for item in raw_results
                ]
            )
        except (RuntimeError, httpx.HTTPError):
            return RecommendationsResponse(results=[])
