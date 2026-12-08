from datetime import UTC, date, datetime
from uuid import UUID

from sqlalchemy import Select, func, inspect, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.game import (
    Developer,
    Game,
    GameScreenshot,
    GameTrailer,
    Genre,
    Platform,
    Publisher,
    Tag,
)


class GameRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    def _detail_options(self, stmt: Select) -> Select:
        return stmt.options(
            selectinload(Game.genres),
            selectinload(Game.platforms),
            selectinload(Game.tags),
            selectinload(Game.developers),
            selectinload(Game.publishers),
            selectinload(Game.screenshots),
            selectinload(Game.trailers),
        )

    async def get_by_id(self, game_id: UUID) -> Game | None:
        result = await self.session.execute(
            self._detail_options(select(Game).where(Game.id == game_id))
        )
        return result.scalar_one_or_none()

    async def get_by_slug(self, slug: str) -> Game | None:
        result = await self.session.execute(
            self._detail_options(select(Game).where(Game.slug == slug))
        )
        return result.scalar_one_or_none()

    async def get_by_rawg_id(self, rawg_id: int) -> Game | None:
        result = await self.session.execute(
            self._detail_options(select(Game).where(Game.rawg_id == rawg_id))
        )
        return result.scalar_one_or_none()

    async def get_by_ids(self, game_ids: list[UUID]) -> list[Game]:
        if not game_ids:
            return []
        result = await self.session.execute(
            self._detail_options(select(Game).where(Game.id.in_(game_ids)))
        )
        games = list(result.scalars().all())
        by_id = {game.id: game for game in games}
        return [by_id[gid] for gid in game_ids if gid in by_id]

    async def map_rawg_ids_to_local(self, rawg_ids: list[int]) -> dict[int, Game]:
        if not rawg_ids:
            return {}
        result = await self.session.execute(
            select(Game)
            .options(selectinload(Game.genres), selectinload(Game.platforms))
            .where(Game.rawg_id.in_(rawg_ids))
        )
        return {game.rawg_id: game for game in result.scalars().all()}

    async def list_local(
        self,
        *,
        q: str | None = None,
        genre_slug: str | None = None,
        platform_slug: str | None = None,
        ordering: str = "name",
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Game], int]:
        stmt = select(Game).options(selectinload(Game.genres), selectinload(Game.platforms))
        count_stmt = select(func.count()).select_from(Game)

        if q and q.strip():
            pattern = f"%{q.strip()}%"
            stmt = stmt.where(or_(Game.name.ilike(pattern), Game.slug.ilike(pattern)))
            count_stmt = count_stmt.where(or_(Game.name.ilike(pattern), Game.slug.ilike(pattern)))

        if genre_slug:
            stmt = stmt.join(Game.genres).where(Genre.slug == genre_slug)
            count_stmt = count_stmt.join(Game.genres).where(Genre.slug == genre_slug)

        if platform_slug:
            stmt = stmt.join(Game.platforms).where(Platform.slug == platform_slug)
            count_stmt = count_stmt.join(Game.platforms).where(Platform.slug == platform_slug)

        order_map = {
            "name": Game.name.asc(),
            "-name": Game.name.desc(),
            "released": Game.released_at.asc().nullslast(),
            "-released": Game.released_at.desc().nullslast(),
            "metacritic": Game.metacritic.asc().nullslast(),
            "-metacritic": Game.metacritic.desc().nullslast(),
        }
        stmt = stmt.order_by(order_map.get(ordering, Game.name.asc()))
        stmt = stmt.offset((page - 1) * page_size).limit(page_size)

        total = int((await self.session.execute(count_stmt)).scalar_one())
        games = list((await self.session.execute(stmt)).scalars().unique().all())
        return games, total

    async def list_genres(self) -> list[Genre]:
        result = await self.session.execute(select(Genre).order_by(Genre.name.asc()))
        return list(result.scalars().all())

    async def list_platforms(self) -> list[Platform]:
        result = await self.session.execute(select(Platform).order_by(Platform.name.asc()))
        return list(result.scalars().all())

    async def get_or_create_genre(self, *, rawg_id: int, name: str, slug: str) -> Genre:
        result = await self.session.execute(select(Genre).where(Genre.rawg_id == rawg_id))
        genre = result.scalar_one_or_none()
        if genre:
            genre.name = name
            genre.slug = slug
            return genre
        genre = Genre(rawg_id=rawg_id, name=name, slug=slug)
        self.session.add(genre)
        await self.session.flush()
        return genre

    async def get_or_create_platform(self, *, rawg_id: int, name: str, slug: str) -> Platform:
        result = await self.session.execute(select(Platform).where(Platform.rawg_id == rawg_id))
        platform = result.scalar_one_or_none()
        if platform:
            platform.name = name
            platform.slug = slug
            return platform
        platform = Platform(rawg_id=rawg_id, name=name, slug=slug)
        self.session.add(platform)
        await self.session.flush()
        return platform

    async def get_or_create_tag(self, *, rawg_id: int, name: str, slug: str) -> Tag:
        result = await self.session.execute(select(Tag).where(Tag.rawg_id == rawg_id))
        tag = result.scalar_one_or_none()
        if tag:
            tag.name = name
            tag.slug = slug
            return tag
        tag = Tag(rawg_id=rawg_id, name=name, slug=slug)
        self.session.add(tag)
        await self.session.flush()
        return tag

    async def get_or_create_developer(self, *, rawg_id: int, name: str, slug: str) -> Developer:
        result = await self.session.execute(select(Developer).where(Developer.rawg_id == rawg_id))
        developer = result.scalar_one_or_none()
        if developer:
            developer.name = name
            developer.slug = slug
            return developer
        developer = Developer(rawg_id=rawg_id, name=name, slug=slug)
        self.session.add(developer)
        await self.session.flush()
        return developer

    async def get_or_create_publisher(self, *, rawg_id: int, name: str, slug: str) -> Publisher:
        result = await self.session.execute(select(Publisher).where(Publisher.rawg_id == rawg_id))
        publisher = result.scalar_one_or_none()
        if publisher:
            publisher.name = name
            publisher.slug = slug
            return publisher
        publisher = Publisher(rawg_id=rawg_id, name=name, slug=slug)
        self.session.add(publisher)
        await self.session.flush()
        return publisher

    async def upsert_from_rawg(
        self,
        data: dict,
        *,
        screenshots: list[dict] | None = None,
        trailers: list[dict] | None = None,
    ) -> Game:
        rawg_id = data["id"]
        game = await self.get_by_rawg_id(rawg_id)
        if game is None:
            game = Game(rawg_id=rawg_id, slug=data["slug"], name=data["name"])
            self.session.add(game)

        game.slug = data.get("slug") or game.slug
        game.name = data.get("name") or game.name
        game.description = data.get("description_raw") or data.get("description") or game.description
        game.background_image = data.get("background_image")
        game.metacritic = data.get("metacritic")

        released = data.get("released")
        if released:
            game.released_at = date.fromisoformat(released) if isinstance(released, str) else released
        else:
            game.released_at = None

        genres: list[Genre] = []
        for item in data.get("genres") or []:
            genres.append(
                await self.get_or_create_genre(
                    rawg_id=item["id"],
                    name=item["name"],
                    slug=item["slug"],
                )
            )

        platforms: list[Platform] = []
        for item in data.get("platforms") or []:
            platform_data = item.get("platform") if isinstance(item, dict) and "platform" in item else item
            if not platform_data:
                continue
            platforms.append(
                await self.get_or_create_platform(
                    rawg_id=platform_data["id"],
                    name=platform_data["name"],
                    slug=platform_data["slug"],
                )
            )

        tags: list[Tag] = []
        for item in data.get("tags") or []:
            tags.append(
                await self.get_or_create_tag(
                    rawg_id=item["id"],
                    name=item["name"],
                    slug=item["slug"],
                )
            )

        developers: list[Developer] = []
        for item in data.get("developers") or []:
            developers.append(
                await self.get_or_create_developer(
                    rawg_id=item["id"],
                    name=item["name"],
                    slug=item["slug"],
                )
            )

        publishers: list[Publisher] = []
        for item in data.get("publishers") or []:
            publishers.append(
                await self.get_or_create_publisher(
                    rawg_id=item["id"],
                    name=item["name"],
                    slug=item["slug"],
                )
            )

        # get_or_create_* flushes the session, which inserts a brand-new Game
        # before its collections exist. Replacing or clearing an unloaded
        # collection then lazy-loads in sync code and raises MissingGreenlet.
        await self._ensure_collections_loaded(
            game,
            "genres",
            "platforms",
            "tags",
            "developers",
            "publishers",
            "screenshots",
            "trailers",
        )
        game.genres = genres
        game.platforms = platforms
        game.tags = tags
        game.developers = developers
        game.publishers = publishers
        game.synced_at = datetime.now(UTC)

        await self.session.flush()

        if screenshots is not None:
            await self._ensure_collections_loaded(game, "screenshots")
            game.screenshots.clear()
            await self.session.flush()
            for item in screenshots:
                image_url = item.get("image") or item.get("image_url")
                if not image_url:
                    continue
                game.screenshots.append(
                    GameScreenshot(
                        rawg_id=item.get("id"),
                        image_url=image_url,
                        width=item.get("width"),
                        height=item.get("height"),
                    )
                )

        if trailers is not None:
            await self._ensure_collections_loaded(game, "trailers")
            game.trailers.clear()
            await self.session.flush()
            for item in trailers:
                data_obj = item.get("data") or {}
                game.trailers.append(
                    GameTrailer(
                        rawg_id=item.get("id"),
                        name=item.get("name"),
                        preview_image=item.get("preview"),
                        data_max=data_obj.get("max"),
                        data_480=data_obj.get("480"),
                    )
                )

        await self.session.flush()
        await self.session.refresh(
            game,
            attribute_names=[
                "genres",
                "platforms",
                "tags",
                "developers",
                "publishers",
                "screenshots",
                "trailers",
            ],
        )
        return game

    async def _ensure_collections_loaded(self, game: Game, *names: str) -> None:
        state = inspect(game)
        if not state.persistent:
            for name in names:
                if name in state.unloaded:
                    setattr(game, name, [])
            return
        missing = [name for name in names if name in state.unloaded]
        if missing:
            await self.session.refresh(game, attribute_names=missing)
