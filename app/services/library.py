from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.content import ActivityEventType
from app.repositories.content import ActivityRepository
from app.repositories.game import GameRepository
from app.repositories.library import FavoriteGamesRepository, LibraryRepository, RatingRepository
from app.schemas.game import GameListItem, LibraryEntryOut, RatingOut
from app.schemas.library import (
    FavoriteGamesResponse,
    FavoriteGamesUpdateRequest,
    LibraryFavoritePatch,
    LibraryListResponse,
    LibraryUpsertRequest,
    RatingUpsertRequest,
)
from app.services.games import game_to_list_item, library_to_out, rating_to_out


class LibraryService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.games = GameRepository(session)
        self.library = LibraryRepository(session)
        self.ratings = RatingRepository(session)
        self.favorites = FavoriteGamesRepository(session)
        self.activity = ActivityRepository(session)

    async def _require_game(self, game_id: UUID):
        game = await self.games.get_by_id(game_id)
        if game is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=(
                    "Game not found in local catalog. Open the game detail endpoint first "
                    "so it is synced from RAWG, then retry with the local game UUID."
                ),
            )
        return game

    async def list_library(
        self,
        *,
        user_id: UUID,
        status: str | None = None,
        is_favorite: bool | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> LibraryListResponse:
        page_size = min(max(page_size, 1), 50)
        entries, total = await self.library.list_entries(
            user_id=user_id,
            status=status,
            is_favorite=is_favorite,
            page=page,
            page_size=page_size,
        )
        return LibraryListResponse(
            count=total,
            page=page,
            page_size=page_size,
            results=[library_to_out(entry) for entry in entries],
        )

    async def upsert_library(
        self,
        *,
        user_id: UUID,
        game_id: UUID,
        payload: LibraryUpsertRequest,
    ) -> LibraryEntryOut:
        await self._require_game(game_id)
        entry = await self.library.upsert_entry(
            user_id=user_id,
            game_id=game_id,
            status=payload.status.value,
            notes=payload.notes,
            hours_played=payload.hours_played,
            started_at=payload.started_at,
            finished_at=payload.finished_at,
            is_favorite=payload.is_favorite,
        )
        await self.activity.create(
            user_id=user_id,
            event_type=ActivityEventType.library_updated.value,
            entity_type="library",
            entity_id=entry.id,
            payload={"game_id": str(game_id), "status": payload.status.value},
        )
        return library_to_out(entry)

    async def patch_favorite(
        self,
        *,
        user_id: UUID,
        game_id: UUID,
        payload: LibraryFavoritePatch,
    ) -> LibraryEntryOut:
        entry = await self.library.set_favorite(
            user_id=user_id,
            game_id=game_id,
            is_favorite=payload.is_favorite,
        )
        if entry is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Library entry not found")
        return library_to_out(entry)

    async def delete_library(self, *, user_id: UUID, game_id: UUID) -> None:
        deleted = await self.library.delete_entry(user_id=user_id, game_id=game_id)
        if not deleted:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Library entry not found")

    async def upsert_rating(
        self,
        *,
        user_id: UUID,
        game_id: UUID,
        payload: RatingUpsertRequest,
    ) -> RatingOut:
        await self._require_game(game_id)
        rating = await self.ratings.upsert(user_id=user_id, game_id=game_id, score=payload.score)
        await self.activity.create(
            user_id=user_id,
            event_type=ActivityEventType.rating_created.value,
            entity_type="rating",
            entity_id=rating.id,
            payload={"game_id": str(game_id), "score": str(payload.score)},
        )
        return rating_to_out(rating)

    async def get_rating(self, *, user_id: UUID, game_id: UUID) -> RatingOut:
        rating = await self.ratings.get(user_id=user_id, game_id=game_id)
        if rating is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rating not found")
        return rating_to_out(rating)

    async def delete_rating(self, *, user_id: UUID, game_id: UUID) -> None:
        deleted = await self.ratings.delete(user_id=user_id, game_id=game_id)
        if not deleted:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rating not found")

    async def get_favorite_games(self, *, user_id: UUID) -> FavoriteGamesResponse:
        favorites = await self.favorites.list_for_user(user_id)
        games: list[GameListItem] = []
        for favorite in favorites:
            if favorite.game is not None:
                games.append(game_to_list_item(favorite.game))
        return FavoriteGamesResponse(games=games)

    async def set_favorite_games(
        self,
        *,
        user_id: UUID,
        payload: FavoriteGamesUpdateRequest,
    ) -> FavoriteGamesResponse:
        if len(payload.game_ids) != len(set(payload.game_ids)):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="game_ids must be unique",
            )
        for game_id in payload.game_ids:
            await self._require_game(game_id)
        await self.favorites.replace_for_user(user_id=user_id, game_ids=payload.game_ids)
        return await self.get_favorite_games(user_id=user_id)
