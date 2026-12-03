from decimal import Decimal
from uuid import UUID

from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.content import (
    ActivityEvent,
    GameList,
    ListGame,
    ListLike,
    Review,
    ReviewAttachment,
    ReviewComment,
    ReviewCommentLike,
    ReviewLike,
    ReviewSave,
)
from app.models.game import Game, Genre, Platform, game_genres, game_platforms
from app.models.library import Rating


class ReviewRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, review_id: UUID) -> Review | None:
        result = await self.session.execute(
            select(Review)
            .options(
                selectinload(Review.attachments),
                selectinload(Review.game).selectinload(Game.genres),
                selectinload(Review.game).selectinload(Game.platforms),
            )
            .where(Review.id == review_id)
        )
        return result.scalar_one_or_none()

    async def get_by_user_game(self, *, user_id: UUID, game_id: UUID) -> Review | None:
        result = await self.session.execute(
            select(Review).where(Review.user_id == user_id, Review.game_id == game_id)
        )
        return result.scalar_one_or_none()

    async def create(
        self,
        *,
        user_id: UUID,
        game_id: UUID,
        title: str | None,
        body: str,
        score: Decimal | None,
        has_spoilers: bool,
    ) -> Review:
        review = Review(
            user_id=user_id,
            game_id=game_id,
            title=title,
            body=body,
            score=score,
            has_spoilers=has_spoilers,
        )
        self.session.add(review)
        await self.session.flush()
        return await self.get_by_id(review.id)  # type: ignore[return-value]

    async def list_reviews(
        self,
        *,
        game_id: UUID | None = None,
        user_id: UUID | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Review], int]:
        filters = []
        if game_id is not None:
            filters.append(Review.game_id == game_id)
        if user_id is not None:
            filters.append(Review.user_id == user_id)

        count_stmt = select(func.count()).select_from(Review)
        if filters:
            count_stmt = count_stmt.where(*filters)
        total = int((await self.session.execute(count_stmt)).scalar_one())

        stmt = (
            select(Review)
            .options(
                selectinload(Review.attachments),
                selectinload(Review.game).selectinload(Game.genres),
                selectinload(Review.game).selectinload(Game.platforms),
            )
            .order_by(Review.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        if filters:
            stmt = stmt.where(*filters)
        reviews = list((await self.session.execute(stmt)).scalars().all())
        return reviews, total

    async def delete(self, review_id: UUID) -> bool:
        result = await self.session.execute(delete(Review).where(Review.id == review_id))
        return result.rowcount > 0

    async def count_likes(self, review_id: UUID) -> int:
        result = await self.session.execute(
            select(func.count()).select_from(ReviewLike).where(ReviewLike.review_id == review_id)
        )
        return int(result.scalar_one())

    async def count_saves(self, review_id: UUID) -> int:
        result = await self.session.execute(
            select(func.count()).select_from(ReviewSave).where(ReviewSave.review_id == review_id)
        )
        return int(result.scalar_one())

    async def count_comments(self, review_id: UUID) -> int:
        result = await self.session.execute(
            select(func.count()).select_from(ReviewComment).where(ReviewComment.review_id == review_id)
        )
        return int(result.scalar_one())

    async def has_liked(self, *, review_id: UUID, user_id: UUID) -> bool:
        result = await self.session.execute(
            select(ReviewLike.id).where(
                ReviewLike.review_id == review_id,
                ReviewLike.user_id == user_id,
            )
        )
        return result.scalar_one_or_none() is not None

    async def has_saved(self, *, review_id: UUID, user_id: UUID) -> bool:
        result = await self.session.execute(
            select(ReviewSave.id).where(
                ReviewSave.review_id == review_id,
                ReviewSave.user_id == user_id,
            )
        )
        return result.scalar_one_or_none() is not None

    async def add_like(self, *, review_id: UUID, user_id: UUID) -> ReviewLike | None:
        if await self.has_liked(review_id=review_id, user_id=user_id):
            return None
        like = ReviewLike(review_id=review_id, user_id=user_id)
        self.session.add(like)
        await self.session.flush()
        return like

    async def remove_like(self, *, review_id: UUID, user_id: UUID) -> bool:
        result = await self.session.execute(
            delete(ReviewLike).where(
                ReviewLike.review_id == review_id,
                ReviewLike.user_id == user_id,
            )
        )
        return result.rowcount > 0

    async def add_save(self, *, review_id: UUID, user_id: UUID) -> ReviewSave | None:
        if await self.has_saved(review_id=review_id, user_id=user_id):
            return None
        save = ReviewSave(review_id=review_id, user_id=user_id)
        self.session.add(save)
        await self.session.flush()
        return save

    async def remove_save(self, *, review_id: UUID, user_id: UUID) -> bool:
        result = await self.session.execute(
            delete(ReviewSave).where(
                ReviewSave.review_id == review_id,
                ReviewSave.user_id == user_id,
            )
        )
        return result.rowcount > 0

    async def list_comments(
        self,
        *,
        review_id: UUID,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[ReviewComment], int]:
        filters = [ReviewComment.review_id == review_id]
        total = int(
            (
                await self.session.execute(
                    select(func.count()).select_from(ReviewComment).where(*filters)
                )
            ).scalar_one()
        )
        stmt = (
            select(ReviewComment)
            .where(*filters)
            .order_by(ReviewComment.created_at.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        comments = list((await self.session.execute(stmt)).scalars().all())
        return comments, total

    async def get_comment(self, comment_id: UUID) -> ReviewComment | None:
        result = await self.session.execute(
            select(ReviewComment).where(ReviewComment.id == comment_id)
        )
        return result.scalar_one_or_none()

    async def create_comment(
        self,
        *,
        review_id: UUID,
        user_id: UUID,
        body: str,
        parent_id: UUID | None,
    ) -> ReviewComment:
        comment = ReviewComment(
            review_id=review_id,
            user_id=user_id,
            body=body,
            parent_id=parent_id,
        )
        self.session.add(comment)
        await self.session.flush()
        await self.session.refresh(comment)
        return comment

    async def delete_comment(self, comment_id: UUID) -> bool:
        result = await self.session.execute(
            delete(ReviewComment).where(ReviewComment.id == comment_id)
        )
        return result.rowcount > 0

    async def count_comment_likes(self, comment_id: UUID) -> int:
        result = await self.session.execute(
            select(func.count())
            .select_from(ReviewCommentLike)
            .where(ReviewCommentLike.comment_id == comment_id)
        )
        return int(result.scalar_one())

    async def has_liked_comment(self, *, comment_id: UUID, user_id: UUID) -> bool:
        result = await self.session.execute(
            select(ReviewCommentLike.id).where(
                ReviewCommentLike.comment_id == comment_id,
                ReviewCommentLike.user_id == user_id,
            )
        )
        return result.scalar_one_or_none() is not None

    async def next_attachment_position(self, review_id: UUID) -> int:
        result = await self.session.execute(
            select(func.coalesce(func.max(ReviewAttachment.position), -1)).where(
                ReviewAttachment.review_id == review_id
            )
        )
        return int(result.scalar_one()) + 1

    async def add_attachment(
        self,
        *,
        review_id: UUID,
        url: str,
        mime_type: str,
        size_bytes: int,
        position: int,
        storage_path: str,
    ) -> ReviewAttachment:
        attachment = ReviewAttachment(
            review_id=review_id,
            url=url,
            mime_type=mime_type,
            size_bytes=size_bytes,
            position=position,
            storage_path=storage_path,
        )
        self.session.add(attachment)
        await self.session.flush()
        await self.session.refresh(attachment)
        return attachment

    async def get_attachment(self, attachment_id: UUID) -> ReviewAttachment | None:
        result = await self.session.execute(
            select(ReviewAttachment).where(ReviewAttachment.id == attachment_id)
        )
        return result.scalar_one_or_none()

    async def delete_attachment(self, attachment_id: UUID) -> bool:
        result = await self.session.execute(
            delete(ReviewAttachment).where(ReviewAttachment.id == attachment_id)
        )
        return result.rowcount > 0


class ListRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, list_id: UUID, *, with_items: bool = True) -> GameList | None:
        options = []
        if with_items:
            options.append(
                selectinload(GameList.items)
                .selectinload(ListGame.game)
                .selectinload(Game.genres)
            )
            options.append(
                selectinload(GameList.items)
                .selectinload(ListGame.game)
                .selectinload(Game.platforms)
            )
        stmt = select(GameList).where(GameList.id == list_id)
        if options:
            stmt = stmt.options(*options)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create(
        self,
        *,
        user_id: UUID,
        title: str,
        description: str | None,
        privacy: str,
    ) -> GameList:
        game_list = GameList(
            user_id=user_id,
            title=title,
            description=description,
            privacy=privacy,
        )
        self.session.add(game_list)
        await self.session.flush()
        return await self.get_by_id(game_list.id)  # type: ignore[return-value]

    async def list_lists(
        self,
        *,
        viewer_id: UUID | None,
        user_id: UUID | None = None,
        privacy: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[GameList], int]:
        filters = []
        if user_id is not None:
            filters.append(GameList.user_id == user_id)

        if privacy is not None:
            filters.append(GameList.privacy == privacy)
            if privacy == "private":
                if viewer_id is None:
                    return [], 0
                filters.append(GameList.user_id == viewer_id)
            elif privacy == "unlisted":
                # Unlisted only visible in filtered list when owned by viewer
                # (or when requesting own lists). Discovery is by direct link.
                if viewer_id is None:
                    return [], 0
                filters.append(GameList.user_id == viewer_id)
        else:
            # Default discoverability: public always; own private/unlisted for owner
            if viewer_id is not None:
                if user_id is not None and user_id == viewer_id:
                    pass  # owner sees all their lists
                elif user_id is not None:
                    filters.append(GameList.privacy == "public")
                else:
                    filters.append(
                        or_(
                            GameList.privacy == "public",
                            GameList.user_id == viewer_id,
                        )
                    )
            else:
                filters.append(GameList.privacy == "public")

        count_stmt = select(func.count()).select_from(GameList)
        if filters:
            count_stmt = count_stmt.where(*filters)
        total = int((await self.session.execute(count_stmt)).scalar_one())

        stmt = (
            select(GameList)
            .order_by(GameList.updated_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        if filters:
            stmt = stmt.where(*filters)
        lists = list((await self.session.execute(stmt)).scalars().all())
        return lists, total

    async def delete(self, list_id: UUID) -> bool:
        result = await self.session.execute(delete(GameList).where(GameList.id == list_id))
        return result.rowcount > 0

    async def count_likes(self, list_id: UUID) -> int:
        result = await self.session.execute(
            select(func.count()).select_from(ListLike).where(ListLike.list_id == list_id)
        )
        return int(result.scalar_one())

    async def count_games(self, list_id: UUID) -> int:
        result = await self.session.execute(
            select(func.count()).select_from(ListGame).where(ListGame.list_id == list_id)
        )
        return int(result.scalar_one())

    async def has_liked(self, *, list_id: UUID, user_id: UUID) -> bool:
        result = await self.session.execute(
            select(ListLike.id).where(ListLike.list_id == list_id, ListLike.user_id == user_id)
        )
        return result.scalar_one_or_none() is not None

    async def add_like(self, *, list_id: UUID, user_id: UUID) -> ListLike | None:
        if await self.has_liked(list_id=list_id, user_id=user_id):
            return None
        like = ListLike(list_id=list_id, user_id=user_id)
        self.session.add(like)
        await self.session.flush()
        return like

    async def remove_like(self, *, list_id: UUID, user_id: UUID) -> bool:
        result = await self.session.execute(
            delete(ListLike).where(ListLike.list_id == list_id, ListLike.user_id == user_id)
        )
        return result.rowcount > 0

    async def get_list_game(self, *, list_id: UUID, game_id: UUID) -> ListGame | None:
        result = await self.session.execute(
            select(ListGame).where(ListGame.list_id == list_id, ListGame.game_id == game_id)
        )
        return result.scalar_one_or_none()

    async def next_game_position(self, list_id: UUID) -> int:
        result = await self.session.execute(
            select(func.coalesce(func.max(ListGame.position), -1)).where(ListGame.list_id == list_id)
        )
        return int(result.scalar_one()) + 1

    async def add_game(
        self,
        *,
        list_id: UUID,
        game_id: UUID,
        position: int,
        item_comment: str | None,
    ) -> ListGame:
        item = ListGame(
            list_id=list_id,
            game_id=game_id,
            position=position,
            item_comment=item_comment,
        )
        self.session.add(item)
        await self.session.flush()
        await self.session.refresh(item)
        return item

    async def remove_game(self, *, list_id: UUID, game_id: UUID) -> bool:
        result = await self.session.execute(
            delete(ListGame).where(ListGame.list_id == list_id, ListGame.game_id == game_id)
        )
        return result.rowcount > 0

    async def list_items(self, list_id: UUID) -> list[ListGame]:
        result = await self.session.execute(
            select(ListGame)
            .options(
                selectinload(ListGame.game).selectinload(Game.genres),
                selectinload(ListGame.game).selectinload(Game.platforms),
            )
            .where(ListGame.list_id == list_id)
            .order_by(ListGame.position.asc())
        )
        return list(result.scalars().all())


class RankingRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def global_mean(self) -> Decimal | None:
        result = await self.session.execute(select(func.avg(Rating.score)))
        average = result.scalar_one_or_none()
        if average is None:
            return None
        return Decimal(str(average)).quantize(Decimal("0.0001"))

    async def game_rating_aggregates(
        self,
        *,
        genre_slug: str | None = None,
        platform_slug: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[tuple[UUID, int, Decimal]], int]:
        filters = []
        join_game = genre_slug is not None or platform_slug is not None

        base = select(
            Rating.game_id.label("game_id"),
            func.count(Rating.id).label("rating_count"),
            func.avg(Rating.score).label("rating_average"),
        )
        if join_game:
            base = base.join(Game, Game.id == Rating.game_id)
        if genre_slug is not None:
            base = base.join(game_genres, game_genres.c.game_id == Game.id).join(
                Genre, Genre.id == game_genres.c.genre_id
            )
            filters.append(Genre.slug == genre_slug)
        if platform_slug is not None:
            base = base.join(game_platforms, game_platforms.c.game_id == Game.id).join(
                Platform, Platform.id == game_platforms.c.platform_id
            )
            filters.append(Platform.slug == platform_slug)

        if filters:
            base = base.where(*filters)

        grouped = base.group_by(Rating.game_id).subquery()

        count_stmt = select(func.count()).select_from(grouped)
        total = int((await self.session.execute(count_stmt)).scalar_one())

        stmt = (
            select(grouped.c.game_id, grouped.c.rating_count, grouped.c.rating_average)
            .order_by(grouped.c.rating_average.desc(), grouped.c.rating_count.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        # Note: ordering by raw average here; Bayesian reorder happens in service after C is known.
        # For proper ranking we fetch all aggregates when filtering small sets, or reorder in service
        # after computing Bayesian for the page window. Service will re-query with bayesian sort.
        rows = list((await self.session.execute(stmt)).all())
        parsed = [
            (row.game_id, int(row.rating_count), Decimal(str(row.rating_average)).quantize(Decimal("0.0001")))
            for row in rows
        ]
        return parsed, total

    async def all_game_rating_aggregates(
        self,
        *,
        genre_slug: str | None = None,
        platform_slug: str | None = None,
    ) -> list[tuple[UUID, int, Decimal]]:
        filters = []
        join_game = genre_slug is not None or platform_slug is not None

        stmt = select(
            Rating.game_id.label("game_id"),
            func.count(Rating.id).label("rating_count"),
            func.avg(Rating.score).label("rating_average"),
        )
        if join_game:
            stmt = stmt.join(Game, Game.id == Rating.game_id)
        if genre_slug is not None:
            stmt = stmt.join(game_genres, game_genres.c.game_id == Game.id).join(
                Genre, Genre.id == game_genres.c.genre_id
            )
            filters.append(Genre.slug == genre_slug)
        if platform_slug is not None:
            stmt = stmt.join(game_platforms, game_platforms.c.game_id == Game.id).join(
                Platform, Platform.id == game_platforms.c.platform_id
            )
            filters.append(Platform.slug == platform_slug)
        if filters:
            stmt = stmt.where(*filters)
        stmt = stmt.group_by(Rating.game_id)

        rows = list((await self.session.execute(stmt)).all())
        return [
            (row.game_id, int(row.rating_count), Decimal(str(row.rating_average)).quantize(Decimal("0.0001")))
            for row in rows
        ]

    async def user_top_ratings(
        self,
        *,
        user_id: UUID,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Rating], int]:
        filters = [Rating.user_id == user_id]
        total = int(
            (
                await self.session.execute(
                    select(func.count()).select_from(Rating).where(*filters)
                )
            ).scalar_one()
        )
        stmt = (
            select(Rating)
            .options(
                selectinload(Rating.game).selectinload(Game.genres),
                selectinload(Rating.game).selectinload(Game.platforms),
            )
            .where(*filters)
            .order_by(Rating.score.desc(), Rating.updated_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        ratings = list((await self.session.execute(stmt)).scalars().all())
        return ratings, total


class ActivityRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(
        self,
        *,
        user_id: UUID,
        event_type: str,
        entity_type: str,
        entity_id: UUID,
        payload: dict | None = None,
    ) -> ActivityEvent:
        event = ActivityEvent(
            user_id=user_id,
            event_type=event_type,
            entity_type=entity_type,
            entity_id=entity_id,
            payload=payload or {},
        )
        self.session.add(event)
        await self.session.flush()
        return event
