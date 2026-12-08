from datetime import date, timedelta
from uuid import UUID

import httpx
import redis.asyncio as redis
from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.game import Game
from app.models.library import Rating, UserGameLibrary
from app.repositories.game import GameRepository
from app.repositories.library import FavoriteGamesRepository, LibraryRepository, RatingRepository
from app.schemas.game import (
    CompanyOut,
    DiscoverResponse,
    DiscoverSection,
    GameDetail,
    GameListItem,
    GameSearchResponse,
    GenreOut,
    LibraryEntryOut,
    PlatformOut,
    RatingOut,
    RatingsSummary,
    ScreenshotOut,
    TagOut,
    TrailerOut,
)
from app.services.rawg import RawgService


def _parse_released(value: str | date | None) -> date | str | None:
    if value is None:
        return None
    if isinstance(value, date):
        return value
    return value


def game_to_list_item(game: Game) -> GameListItem:
    return GameListItem(
        id=game.id,
        rawg_id=game.rawg_id,
        slug=game.slug,
        name=game.name,
        background_image=game.background_image,
        released_at=game.released_at,
        metacritic=game.metacritic,
        genres=[GenreOut(id=g.id, name=g.name, slug=g.slug) for g in game.genres],
        platforms=[PlatformOut(id=p.id, name=p.name, slug=p.slug) for p in game.platforms],
    )


def library_to_out(entry: UserGameLibrary, *, include_game: bool = True) -> LibraryEntryOut:
    return LibraryEntryOut(
        id=entry.id,
        game_id=entry.game_id,
        game=game_to_list_item(entry.game) if include_game and entry.game is not None else None,
        status=entry.status,
        notes=entry.notes,
        hours_played=entry.hours_played,
        started_at=entry.started_at,
        finished_at=entry.finished_at,
        is_favorite=entry.is_favorite,
        updated_at=entry.updated_at,
    )


def rating_to_out(rating: Rating) -> RatingOut:
    return RatingOut(game_id=rating.game_id, score=rating.score, updated_at=rating.updated_at)


def game_to_detail(
    game: Game,
    *,
    my_rating: Rating | None = None,
    library_entry: UserGameLibrary | None = None,
    is_favorite: bool | None = None,
) -> GameDetail:
    base = game_to_list_item(game)
    return GameDetail(
        **base.model_dump(),
        description=game.description,
        synced_at=game.synced_at,
        tags=[TagOut(id=t.id, name=t.name, slug=t.slug) for t in game.tags],
        developers=[CompanyOut(id=d.id, name=d.name, slug=d.slug) for d in game.developers],
        publishers=[CompanyOut(id=p.id, name=p.name, slug=p.slug) for p in game.publishers],
        screenshots=[
            ScreenshotOut(id=s.id, image_url=s.image_url, width=s.width, height=s.height)
            for s in game.screenshots
        ],
        trailers=[
            TrailerOut(
                id=t.id,
                name=t.name,
                preview_image=t.preview_image,
                data_max=t.data_max,
                data_480=t.data_480,
            )
            for t in game.trailers
        ],
        my_rating=rating_to_out(my_rating) if my_rating else None,
        library_entry=library_to_out(library_entry, include_game=False) if library_entry else None,
        is_favorite=is_favorite,
    )


def rawg_result_to_list_item(item: dict, *, local_id: UUID | None = None) -> GameListItem:
    genres = [
        GenreOut(id=g.get("id"), name=g["name"], slug=g["slug"])
        for g in item.get("genres") or []
    ]
    platforms: list[PlatformOut] = []
    for entry in item.get("platforms") or []:
        platform = entry.get("platform") if isinstance(entry, dict) else entry
        if not platform:
            continue
        platforms.append(
            PlatformOut(id=platform.get("id"), name=platform["name"], slug=platform["slug"])
        )
    return GameListItem(
        id=local_id,
        rawg_id=item["id"],
        slug=item["slug"],
        name=item["name"],
        background_image=item.get("background_image"),
        released_at=_parse_released(item.get("released")),
        metacritic=item.get("metacritic"),
        genres=genres,
        platforms=platforms,
    )


class GamesService:
    def __init__(self, session: AsyncSession, redis_client: redis.Redis) -> None:
        self.session = session
        self.games = GameRepository(session)
        self.library = LibraryRepository(session)
        self.ratings = RatingRepository(session)
        self.favorites = FavoriteGamesRepository(session)
        self.rawg = RawgService(redis_client)

    async def search(self, *, query: str, page: int = 1) -> GameSearchResponse:
        if not query.strip():
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Query parameter q is required")
        return await self.list_games(q=query.strip(), page=page, page_size=20, source="remote")

    async def list_games(
        self,
        *,
        q: str | None = None,
        genre: str | None = None,
        platform: str | None = None,
        ordering: str = "-added",
        page: int = 1,
        page_size: int = 20,
        source: str = "remote",
    ) -> GameSearchResponse:
        page_size = min(max(page_size, 1), 40)

        if source == "local":
            games, total = await self.games.list_local(
                q=q,
                genre_slug=genre,
                platform_slug=platform,
                ordering=ordering if ordering in {
                    "name", "-name", "released", "-released", "metacritic", "-metacritic"
                } else "name",
                page=page,
                page_size=page_size,
            )
            return GameSearchResponse(
                count=total,
                page=page,
                page_size=page_size,
                results=[game_to_list_item(game) for game in games],
            )

        try:
            data = await self.rawg.list_games(
                search=q.strip() if q else None,
                genres=genre,
                platforms=platform,
                ordering=ordering or None,
                page=page,
                page_size=page_size,
            )
        except RuntimeError as exc:
            games, total = await self.games.list_local(
                q=q,
                genre_slug=genre,
                platform_slug=platform,
                ordering="name",
                page=page,
                page_size=page_size,
            )
            if games:
                return GameSearchResponse(
                    count=total,
                    page=page,
                    page_size=page_size,
                    results=[game_to_list_item(game) for game in games],
                )
            raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
        except httpx.HTTPError as exc:
            games, total = await self.games.list_local(
                q=q,
                genre_slug=genre,
                platform_slug=platform,
                ordering="name",
                page=page,
                page_size=page_size,
            )
            if games:
                return GameSearchResponse(
                    count=total,
                    page=page,
                    page_size=page_size,
                    results=[game_to_list_item(game) for game in games],
                )
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="RAWG list temporarily unavailable",
            ) from exc

        raw_results = data.get("results") or []
        local_map = await self.games.map_rawg_ids_to_local([item["id"] for item in raw_results if "id" in item])
        results = [
            rawg_result_to_list_item(item, local_id=local_map[item["id"]].id if item["id"] in local_map else None)
            for item in raw_results
        ]
        return GameSearchResponse(
            count=data.get("count") or len(results),
            page=page,
            page_size=page_size,
            results=results,
        )

    async def get_by_slug(self, slug: str, *, user_id: UUID | None = None) -> GameDetail:
        game = await self._fetch_and_upsert_detail(slug)
        my_rating = None
        library_entry = None
        is_favorite = None
        if user_id is not None:
            my_rating = await self.ratings.get(user_id=user_id, game_id=game.id)
            library_entry = await self.library.get_entry(user_id=user_id, game_id=game.id)
            top_favorite = await self.favorites.is_top_favorite(user_id=user_id, game_id=game.id)
            is_favorite = bool((library_entry and library_entry.is_favorite) or top_favorite)
        return game_to_detail(
            game,
            my_rating=my_rating,
            library_entry=library_entry,
            is_favorite=is_favorite,
        )

    async def _fetch_and_upsert_detail(self, slug: str) -> Game:
        try:
            rawg_data = await self.rawg.get_game_detail(slug)
            screenshots: list[dict] = []
            trailers: list[dict] = []
            try:
                screenshots = await self.rawg.get_game_screenshots(slug)
            except (httpx.HTTPError, RuntimeError):
                screenshots = []
            try:
                trailers = await self.rawg.get_game_movies(slug)
            except (httpx.HTTPError, RuntimeError):
                trailers = []
            try:
                return await self.games.upsert_from_rawg(
                    rawg_data,
                    screenshots=screenshots,
                    trailers=trailers,
                )
            except IntegrityError:
                # The detail page also requests the rating summary, so two
                # requests can sync the same new game. The loser hits
                # uq_games_rawg_id; return the row the winner committed.
                await self.session.rollback()
                local = await self.games.get_by_slug(slug)
                if local is None and rawg_data.get("id") is not None:
                    local = await self.games.get_by_rawg_id(int(rawg_data["id"]))
                if local is not None:
                    return local
                raise
        except RuntimeError as exc:
            local = await self.games.get_by_slug(slug)
            if local:
                return local
            raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
        except httpx.HTTPStatusError as exc:
            if exc.response is not None and exc.response.status_code == 404:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Game not found") from exc
            local = await self.games.get_by_slug(slug)
            if local:
                return local
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="RAWG unavailable and game was never synced",
            ) from exc
        except httpx.HTTPError as exc:
            local = await self.games.get_by_slug(slug)
            if local:
                return local
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="RAWG unavailable and game was never synced",
            ) from exc

    async def list_genres(self) -> list[GenreOut]:
        local = await self.games.list_genres()
        if local:
            return [GenreOut(id=g.id, name=g.name, slug=g.slug) for g in local]
        try:
            data = await self.rawg.list_genres()
        except (RuntimeError, httpx.HTTPError):
            return []
        return [
            GenreOut(id=item.get("id"), name=item["name"], slug=item["slug"])
            for item in data.get("results") or []
        ]

    async def list_platforms(self) -> list[PlatformOut]:
        local = await self.games.list_platforms()
        if local:
            return [PlatformOut(id=p.id, name=p.name, slug=p.slug) for p in local]
        try:
            data = await self.rawg.list_platforms()
        except (RuntimeError, httpx.HTTPError):
            return []
        return [
            PlatformOut(id=item.get("id"), name=item["name"], slug=item["slug"])
            for item in data.get("results") or []
        ]

    async def discover(self) -> DiscoverResponse:
        today = date.today()
        recent_start = (today - timedelta(days=90)).isoformat()
        recent_end = today.isoformat()
        sections_spec = [
            ("trending", "Trending / Popular", {"ordering": "-added", "cache_suffix": "trending"}),
            (
                "new_releases",
                "New Releases",
                {
                    "ordering": "-released",
                    "cache_suffix": "new_releases",
                    "dates": f"{recent_start},{recent_end}",
                },
            ),
            ("top_rated", "Top Rated", {"ordering": "-metacritic", "cache_suffix": "top_rated"}),
        ]
        sections: list[DiscoverSection] = []
        for key, title, kwargs in sections_spec:
            try:
                data = await self.rawg.discover_section(**kwargs)
                raw_results = data.get("results") or []
                local_map = await self.games.map_rawg_ids_to_local(
                    [item["id"] for item in raw_results if "id" in item]
                )
                items = [
                    rawg_result_to_list_item(
                        item,
                        local_id=local_map[item["id"]].id if item["id"] in local_map else None,
                    )
                    for item in raw_results
                ]
            except (RuntimeError, httpx.HTTPError):
                items = []
            sections.append(DiscoverSection(key=key, title=title, items=items))
        return DiscoverResponse(sections=sections)

    async def ratings_summary(self, slug: str) -> RatingsSummary:
        game = await self.games.get_by_slug(slug)
        if game is None:
            try:
                game = await self._fetch_and_upsert_detail(slug)
            except HTTPException:
                raise
        count, average = await self.ratings.summary(game_id=game.id)
        return RatingsSummary(game_id=game.id, count=count, average=average)
