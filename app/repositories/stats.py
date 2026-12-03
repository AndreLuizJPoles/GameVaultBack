from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.content import GameList, Review
from app.models.game import Game, Genre, game_genres
from app.models.library import LibraryStatus, Rating, UserFavoriteGame, UserGameLibrary
from app.models.social import Follow


class StatsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def library_counts_by_status(self, user_id: UUID) -> dict[str, int]:
        result = await self.session.execute(
            select(UserGameLibrary.status, func.count())
            .where(UserGameLibrary.user_id == user_id)
            .group_by(UserGameLibrary.status)
        )
        counts = {status.value: 0 for status in LibraryStatus}
        for status, count in result.all():
            counts[str(status)] = int(count)
        return counts

    async def library_total(self, user_id: UUID) -> int:
        result = await self.session.execute(
            select(func.count()).select_from(UserGameLibrary).where(UserGameLibrary.user_id == user_id)
        )
        return int(result.scalar_one())

    async def hours_played_sum(self, user_id: UUID) -> Decimal:
        result = await self.session.execute(
            select(func.coalesce(func.sum(UserGameLibrary.hours_played), 0)).where(
                UserGameLibrary.user_id == user_id
            )
        )
        value = result.scalar_one()
        return Decimal(str(value)).quantize(Decimal("0.1"))

    async def ratings_summary_for_user(self, user_id: UUID) -> tuple[int, Decimal | None]:
        result = await self.session.execute(
            select(func.count(Rating.id), func.avg(Rating.score)).where(Rating.user_id == user_id)
        )
        count, average = result.one()
        count_int = int(count or 0)
        if count_int == 0:
            return 0, None
        return count_int, Decimal(str(average)).quantize(Decimal("0.1"))

    async def reviews_count(self, user_id: UUID) -> int:
        result = await self.session.execute(
            select(func.count()).select_from(Review).where(Review.user_id == user_id)
        )
        return int(result.scalar_one())

    async def lists_count(self, user_id: UUID) -> int:
        result = await self.session.execute(
            select(func.count()).select_from(GameList).where(GameList.user_id == user_id)
        )
        return int(result.scalar_one())

    async def followers_count(self, user_id: UUID) -> int:
        result = await self.session.execute(
            select(func.count()).select_from(Follow).where(Follow.following_id == user_id)
        )
        return int(result.scalar_one())

    async def following_count(self, user_id: UUID) -> int:
        result = await self.session.execute(
            select(func.count()).select_from(Follow).where(Follow.follower_id == user_id)
        )
        return int(result.scalar_one())

    async def genre_breakdown(self, user_id: UUID) -> list[tuple[str, str, int]]:
        rated_game_ids = select(Rating.game_id).where(Rating.user_id == user_id)
        library_game_ids = select(UserGameLibrary.game_id).where(UserGameLibrary.user_id == user_id)
        favorite_game_ids = select(UserFavoriteGame.game_id).where(UserFavoriteGame.user_id == user_id)
        relevant_ids = rated_game_ids.union(library_game_ids, favorite_game_ids).subquery()

        stmt = (
            select(Genre.name, Genre.slug, func.count(func.distinct(game_genres.c.game_id)))
            .select_from(game_genres)
            .join(Genre, Genre.id == game_genres.c.genre_id)
            .where(game_genres.c.game_id.in_(select(relevant_ids.c.game_id)))
            .group_by(Genre.name, Genre.slug)
            .order_by(func.count(func.distinct(game_genres.c.game_id)).desc(), Genre.name.asc())
        )
        rows = (await self.session.execute(stmt)).all()
        return [(str(name), str(slug), int(count)) for name, slug, count in rows]

    async def list_library_for_export(self, user_id: UUID) -> list[UserGameLibrary]:
        result = await self.session.execute(
            select(UserGameLibrary)
            .options(selectinload(UserGameLibrary.game))
            .where(UserGameLibrary.user_id == user_id)
            .order_by(UserGameLibrary.updated_at.desc())
        )
        return list(result.scalars().all())

    async def list_ratings_for_export(self, user_id: UUID) -> list[Rating]:
        result = await self.session.execute(
            select(Rating).where(Rating.user_id == user_id).order_by(Rating.updated_at.desc())
        )
        return list(result.scalars().all())

    async def user_owned_game_ids(self, user_id: UUID) -> set[UUID]:
        rated = await self.session.execute(select(Rating.game_id).where(Rating.user_id == user_id))
        library = await self.session.execute(
            select(UserGameLibrary.game_id).where(UserGameLibrary.user_id == user_id)
        )
        favorites = await self.session.execute(
            select(UserFavoriteGame.game_id).where(UserFavoriteGame.user_id == user_id)
        )
        ids: set[UUID] = set()
        ids.update(rated.scalars().all())
        ids.update(library.scalars().all())
        ids.update(favorites.scalars().all())
        return ids

    async def top_genre_slugs(self, user_id: UUID, *, limit: int = 3) -> list[str]:
        breakdown = await self.genre_breakdown(user_id)
        return [slug for _, slug, _ in breakdown[:limit]]

    async def top_tag_slugs(self, user_id: UUID, *, limit: int = 3) -> list[str]:
        from app.models.game import Tag, game_tags

        rated_game_ids = select(Rating.game_id).where(Rating.user_id == user_id)
        library_fav_ids = select(UserGameLibrary.game_id).where(
            UserGameLibrary.user_id == user_id,
            UserGameLibrary.is_favorite.is_(True),
        )
        favorite_ids = select(UserFavoriteGame.game_id).where(UserFavoriteGame.user_id == user_id)
        relevant_ids = rated_game_ids.union(library_fav_ids, favorite_ids).subquery()

        stmt = (
            select(Tag.slug, func.count(func.distinct(game_tags.c.game_id)))
            .select_from(game_tags)
            .join(Tag, Tag.id == game_tags.c.tag_id)
            .where(game_tags.c.game_id.in_(select(relevant_ids.c.game_id)))
            .group_by(Tag.slug)
            .order_by(func.count(func.distinct(game_tags.c.game_id)).desc())
            .limit(limit)
        )
        rows = (await self.session.execute(stmt)).all()
        return [str(slug) for slug, _ in rows]

    async def recommend_local_by_genres(
        self,
        *,
        genre_slugs: list[str],
        exclude_game_ids: set[UUID],
        limit: int = 12,
    ) -> list[Game]:
        if not genre_slugs:
            return []
        stmt = (
            select(Game)
            .options(selectinload(Game.genres), selectinload(Game.platforms))
            .join(Game.genres)
            .where(Genre.slug.in_(genre_slugs))
            .order_by(Game.metacritic.desc().nullslast(), Game.name.asc())
            .limit(limit * 3)
        )
        games = list((await self.session.execute(stmt)).scalars().unique().all())
        filtered = [game for game in games if game.id not in exclude_game_ids]
        return filtered[:limit]

    async def popular_local_games(
        self,
        *,
        exclude_game_ids: set[UUID] | None = None,
        limit: int = 12,
    ) -> list[Game]:
        exclude_game_ids = exclude_game_ids or set()
        stmt = (
            select(Game)
            .options(selectinload(Game.genres), selectinload(Game.platforms))
            .order_by(Game.metacritic.desc().nullslast(), Game.name.asc())
            .limit(limit * 3)
        )
        games = list((await self.session.execute(stmt)).scalars().unique().all())
        filtered = [game for game in games if game.id not in exclude_game_ids]
        return filtered[:limit]
