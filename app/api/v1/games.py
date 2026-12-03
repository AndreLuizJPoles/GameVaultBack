import redis.asyncio as redis
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_optional_current_user
from app.db.redis import redis_dependency
from app.db.session import get_db
from app.schemas.game import (
    DiscoverResponse,
    GameDetail,
    GameSearchResponse,
    GenreOut,
    PlatformOut,
    RatingsSummary,
)
from app.schemas.user import UserOut
from app.services.games import GamesService

router = APIRouter(prefix="/games", tags=["games"])


@router.get("/search", response_model=GameSearchResponse)
async def search_games(
    q: str = Query(default="", min_length=0),
    page: int = Query(default=1, ge=1),
    db: AsyncSession = Depends(get_db),
    redis_client: redis.Redis = Depends(redis_dependency),
) -> GameSearchResponse:
    service = GamesService(db, redis_client)
    return await service.search(query=q, page=page)


@router.get("/discover", response_model=DiscoverResponse)
async def discover_games(
    db: AsyncSession = Depends(get_db),
    redis_client: redis.Redis = Depends(redis_dependency),
) -> DiscoverResponse:
    service = GamesService(db, redis_client)
    return await service.discover()


@router.get("/genres", response_model=list[GenreOut])
async def list_genres(
    db: AsyncSession = Depends(get_db),
    redis_client: redis.Redis = Depends(redis_dependency),
) -> list[GenreOut]:
    service = GamesService(db, redis_client)
    return await service.list_genres()


@router.get("/platforms", response_model=list[PlatformOut])
async def list_platforms(
    db: AsyncSession = Depends(get_db),
    redis_client: redis.Redis = Depends(redis_dependency),
) -> list[PlatformOut]:
    service = GamesService(db, redis_client)
    return await service.list_platforms()


@router.get("", response_model=GameSearchResponse)
async def list_games(
    q: str | None = Query(default=None),
    genre: str | None = Query(default=None, description="Genre slug or RAWG id"),
    platform: str | None = Query(default=None, description="Platform slug or RAWG id"),
    ordering: str = Query(default="-added"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=40),
    source: str = Query(default="remote", pattern="^(remote|local)$"),
    db: AsyncSession = Depends(get_db),
    redis_client: redis.Redis = Depends(redis_dependency),
) -> GameSearchResponse:
    service = GamesService(db, redis_client)
    return await service.list_games(
        q=q,
        genre=genre,
        platform=platform,
        ordering=ordering,
        page=page,
        page_size=page_size,
        source=source,
    )


@router.get("/{slug}/ratings/summary", response_model=RatingsSummary)
async def game_ratings_summary(
    slug: str,
    db: AsyncSession = Depends(get_db),
    redis_client: redis.Redis = Depends(redis_dependency),
) -> RatingsSummary:
    service = GamesService(db, redis_client)
    return await service.ratings_summary(slug)


@router.get("/{slug}", response_model=GameDetail)
async def get_game(
    slug: str,
    db: AsyncSession = Depends(get_db),
    redis_client: redis.Redis = Depends(redis_dependency),
    current_user: UserOut | None = Depends(get_optional_current_user),
) -> GameDetail:
    service = GamesService(db, redis_client)
    user_id = current_user.id if current_user else None
    return await service.get_by_slug(slug, user_id=user_id)
