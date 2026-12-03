from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.game import Game
from app.models.library import Rating, UserFavoriteGame, UserGameLibrary


class LibraryRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_entry(self, *, user_id: UUID, game_id: UUID) -> UserGameLibrary | None:
        result = await self.session.execute(
            select(UserGameLibrary)
            .options(
                selectinload(UserGameLibrary.game).selectinload(Game.genres),
                selectinload(UserGameLibrary.game).selectinload(Game.platforms),
            )
            .where(UserGameLibrary.user_id == user_id, UserGameLibrary.game_id == game_id)
        )
        return result.scalar_one_or_none()

    async def list_entries(
        self,
        *,
        user_id: UUID,
        status: str | None = None,
        is_favorite: bool | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[UserGameLibrary], int]:
        filters = [UserGameLibrary.user_id == user_id]
        if status is not None:
            filters.append(UserGameLibrary.status == status)
        if is_favorite is not None:
            filters.append(UserGameLibrary.is_favorite.is_(is_favorite))

        count_stmt = select(func.count()).select_from(UserGameLibrary).where(*filters)
        total = int((await self.session.execute(count_stmt)).scalar_one())

        stmt = (
            select(UserGameLibrary)
            .options(
                selectinload(UserGameLibrary.game).selectinload(Game.genres),
                selectinload(UserGameLibrary.game).selectinload(Game.platforms),
            )
            .where(*filters)
            .order_by(UserGameLibrary.updated_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        entries = list((await self.session.execute(stmt)).scalars().all())
        return entries, total

    async def upsert_entry(
        self,
        *,
        user_id: UUID,
        game_id: UUID,
        status: str,
        notes: str | None = None,
        hours_played: Decimal | None = None,
        started_at: date | None = None,
        finished_at: date | None = None,
        is_favorite: bool | None = None,
    ) -> UserGameLibrary:
        entry = await self.get_entry(user_id=user_id, game_id=game_id)
        if entry is None:
            entry = UserGameLibrary(user_id=user_id, game_id=game_id, status=status)
            self.session.add(entry)

        entry.status = status
        entry.notes = notes
        entry.hours_played = hours_played
        entry.started_at = started_at
        entry.finished_at = finished_at
        if is_favorite is not None:
            entry.is_favorite = is_favorite

        await self.session.flush()
        return await self.get_entry(user_id=user_id, game_id=game_id)  # type: ignore[return-value]

    async def set_favorite(self, *, user_id: UUID, game_id: UUID, is_favorite: bool) -> UserGameLibrary | None:
        entry = await self.get_entry(user_id=user_id, game_id=game_id)
        if entry is None:
            return None
        entry.is_favorite = is_favorite
        await self.session.flush()
        return entry

    async def delete_entry(self, *, user_id: UUID, game_id: UUID) -> bool:
        result = await self.session.execute(
            delete(UserGameLibrary).where(
                UserGameLibrary.user_id == user_id,
                UserGameLibrary.game_id == game_id,
            )
        )
        return result.rowcount > 0


class RatingRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, *, user_id: UUID, game_id: UUID) -> Rating | None:
        result = await self.session.execute(
            select(Rating).where(Rating.user_id == user_id, Rating.game_id == game_id)
        )
        return result.scalar_one_or_none()

    async def upsert(self, *, user_id: UUID, game_id: UUID, score: Decimal) -> Rating:
        rating = await self.get(user_id=user_id, game_id=game_id)
        if rating is None:
            rating = Rating(user_id=user_id, game_id=game_id, score=score)
            self.session.add(rating)
        else:
            rating.score = score
        await self.session.flush()
        await self.session.refresh(rating)
        return rating

    async def delete(self, *, user_id: UUID, game_id: UUID) -> bool:
        result = await self.session.execute(
            delete(Rating).where(Rating.user_id == user_id, Rating.game_id == game_id)
        )
        return result.rowcount > 0

    async def summary(self, *, game_id: UUID) -> tuple[int, Decimal | None]:
        result = await self.session.execute(
            select(func.count(Rating.id), func.avg(Rating.score)).where(Rating.game_id == game_id)
        )
        count, average = result.one()
        count_int = int(count or 0)
        if count_int == 0:
            return 0, None
        avg_value = Decimal(str(average)).quantize(Decimal("0.1"))
        return count_int, avg_value


class FavoriteGamesRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_for_user(self, user_id: UUID) -> list[UserFavoriteGame]:
        result = await self.session.execute(
            select(UserFavoriteGame)
            .options(
                selectinload(UserFavoriteGame.game).selectinload(Game.genres),
                selectinload(UserFavoriteGame.game).selectinload(Game.platforms),
            )
            .where(UserFavoriteGame.user_id == user_id)
            .order_by(UserFavoriteGame.position.asc())
        )
        return list(result.scalars().all())

    async def replace_for_user(self, *, user_id: UUID, game_ids: list[UUID]) -> list[UserFavoriteGame]:
        await self.session.execute(delete(UserFavoriteGame).where(UserFavoriteGame.user_id == user_id))
        favorites: list[UserFavoriteGame] = []
        for index, game_id in enumerate(game_ids, start=1):
            favorite = UserFavoriteGame(user_id=user_id, game_id=game_id, position=index)
            self.session.add(favorite)
            favorites.append(favorite)
        await self.session.flush()
        return await self.list_for_user(user_id)

    async def is_top_favorite(self, *, user_id: UUID, game_id: UUID) -> bool:
        result = await self.session.execute(
            select(UserFavoriteGame.id).where(
                UserFavoriteGame.user_id == user_id,
                UserFavoriteGame.game_id == game_id,
            )
        )
        return result.scalar_one_or_none() is not None
