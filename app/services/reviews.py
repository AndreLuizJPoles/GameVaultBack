from decimal import Decimal
from uuid import UUID

from fastapi import HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.sanitize import sanitize_plain_text, sanitize_required_text
from app.models.content import ActivityEventType
from app.models.social import NotificationType
from app.repositories.content import ActivityRepository, ReviewRepository
from app.repositories.game import GameRepository
from app.repositories.library import RatingRepository
from app.schemas.content import (
    ReviewAttachmentOut,
    ReviewCommentCreateRequest,
    ReviewCommentListResponse,
    ReviewCommentOut,
    ReviewCreateRequest,
    ReviewListResponse,
    ReviewOut,
    ReviewUpdateRequest,
)
from app.services.games import game_to_list_item
from app.services.notifications import NotificationService
from app.services.public_users import PublicUserLookup
from app.services.storage import StorageService


class ReviewService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.reviews = ReviewRepository(session)
        self.games = GameRepository(session)
        self.ratings = RatingRepository(session)
        self.activity = ActivityRepository(session)
        self.storage = StorageService()
        self.public_users = PublicUserLookup(session)
        self.notifications = NotificationService(session)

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

    async def _require_review(self, review_id: UUID):
        review = await self.reviews.get_by_id(review_id)
        if review is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review not found")
        return review

    async def _to_out(self, review, *, viewer_id: UUID | None = None) -> ReviewOut:
        likes_count = await self.reviews.count_likes(review.id)
        comments_count = await self.reviews.count_comments(review.id)
        saves_count = await self.reviews.count_saves(review.id)
        liked_by_me = False
        saved_by_me = False
        if viewer_id is not None:
            liked_by_me = await self.reviews.has_liked(review_id=review.id, user_id=viewer_id)
            saved_by_me = await self.reviews.has_saved(review_id=review.id, user_id=viewer_id)
        author = await self.public_users.brief(review.user_id)

        return ReviewOut(
            id=review.id,
            user_id=review.user_id,
            game_id=review.game_id,
            title=review.title,
            body=review.body,
            score=review.score,
            has_spoilers=review.has_spoilers,
            likes_count=likes_count,
            comments_count=comments_count,
            saves_count=saves_count,
            liked_by_me=liked_by_me,
            saved_by_me=saved_by_me,
            attachments=[
                ReviewAttachmentOut(
                    id=a.id,
                    url=a.url,
                    mime_type=a.mime_type,
                    size_bytes=a.size_bytes,
                    position=a.position,
                )
                for a in (review.attachments or [])
            ],
            game=game_to_list_item(review.game) if review.game is not None else None,
            author=author,
            created_at=review.created_at,
            updated_at=review.updated_at,
        )

    async def _comment_to_out(self, comment, *, viewer_id: UUID | None = None) -> ReviewCommentOut:
        likes_count = await self.reviews.count_comment_likes(comment.id)
        liked_by_me = False
        if viewer_id is not None:
            liked_by_me = await self.reviews.has_liked_comment(
                comment_id=comment.id,
                user_id=viewer_id,
            )
        author = await self.public_users.brief(comment.user_id)
        return ReviewCommentOut(
            id=comment.id,
            review_id=comment.review_id,
            user_id=comment.user_id,
            parent_id=comment.parent_id,
            body=comment.body,
            likes_count=likes_count,
            liked_by_me=liked_by_me,
            author=author,
            created_at=comment.created_at,
            updated_at=comment.updated_at,
        )

    async def create(self, *, user_id: UUID, payload: ReviewCreateRequest) -> ReviewOut:
        await self._require_game(payload.game_id)
        existing = await self.reviews.get_by_user_game(user_id=user_id, game_id=payload.game_id)
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="You already have a review for this game",
            )

        try:
            body = sanitize_required_text(payload.body, max_length=20000)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

        title = sanitize_plain_text(payload.title, max_length=200)

        review = await self.reviews.create(
            user_id=user_id,
            game_id=payload.game_id,
            title=title,
            body=body,
            score=payload.score,
            has_spoilers=payload.has_spoilers,
        )

        if payload.score is not None:
            await self.ratings.upsert(user_id=user_id, game_id=payload.game_id, score=payload.score)

        await self.activity.create(
            user_id=user_id,
            event_type=ActivityEventType.review_created.value,
            entity_type="review",
            entity_id=review.id,
            payload={"game_id": str(payload.game_id)},
        )
        return await self._to_out(review, viewer_id=user_id)

    async def list_reviews(
        self,
        *,
        viewer_id: UUID | None = None,
        game_id: UUID | None = None,
        user_id: UUID | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> ReviewListResponse:
        page_size = min(max(page_size, 1), 50)
        reviews, total = await self.reviews.list_reviews(
            game_id=game_id,
            user_id=user_id,
            page=page,
            page_size=page_size,
        )
        results = [await self._to_out(review, viewer_id=viewer_id) for review in reviews]
        return ReviewListResponse(count=total, page=page, page_size=page_size, results=results)

    async def get(self, *, review_id: UUID, viewer_id: UUID | None = None) -> ReviewOut:
        review = await self._require_review(review_id)
        return await self._to_out(review, viewer_id=viewer_id)

    async def update(
        self,
        *,
        review_id: UUID,
        user_id: UUID,
        payload: ReviewUpdateRequest,
    ) -> ReviewOut:
        review = await self._require_review(review_id)
        if review.user_id != user_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not the review owner")

        if payload.title is not None:
            review.title = sanitize_plain_text(payload.title, max_length=200)
        if payload.body is not None:
            try:
                review.body = sanitize_required_text(payload.body, max_length=20000)
            except ValueError as exc:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        if payload.has_spoilers is not None:
            review.has_spoilers = payload.has_spoilers
        if payload.score is not None:
            review.score = payload.score
            await self.ratings.upsert(user_id=user_id, game_id=review.game_id, score=payload.score)

        await self.session.flush()
        review = await self._require_review(review_id)
        return await self._to_out(review, viewer_id=user_id)

    async def delete(self, *, review_id: UUID, user_id: UUID) -> None:
        review = await self._require_review(review_id)
        if review.user_id != user_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not the review owner")
        for attachment in list(review.attachments or []):
            await self.storage.delete_object(attachment.storage_path)
        await self.reviews.delete(review_id)

    async def like(self, *, review_id: UUID, user_id: UUID) -> ReviewOut:
        review = await self._require_review(review_id)
        created = await self.reviews.add_like(review_id=review_id, user_id=user_id)
        if created is not None:
            await self.notifications.create_if_needed(
                recipient_id=review.user_id,
                actor_id=user_id,
                type=NotificationType.review_like.value,
                payload={"review_id": str(review.id)},
            )
        return await self.get(review_id=review_id, viewer_id=user_id)

    async def unlike(self, *, review_id: UUID, user_id: UUID) -> None:
        await self._require_review(review_id)
        await self.reviews.remove_like(review_id=review_id, user_id=user_id)

    async def save(self, *, review_id: UUID, user_id: UUID) -> ReviewOut:
        await self._require_review(review_id)
        await self.reviews.add_save(review_id=review_id, user_id=user_id)
        return await self.get(review_id=review_id, viewer_id=user_id)

    async def unsave(self, *, review_id: UUID, user_id: UUID) -> None:
        await self._require_review(review_id)
        await self.reviews.remove_save(review_id=review_id, user_id=user_id)

    async def list_comments(
        self,
        *,
        review_id: UUID,
        viewer_id: UUID | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> ReviewCommentListResponse:
        await self._require_review(review_id)
        page_size = min(max(page_size, 1), 100)
        comments, total = await self.reviews.list_comments(
            review_id=review_id,
            page=page,
            page_size=page_size,
        )
        results = [await self._comment_to_out(comment, viewer_id=viewer_id) for comment in comments]
        return ReviewCommentListResponse(
            count=total,
            page=page,
            page_size=page_size,
            results=results,
        )

    async def add_comment(
        self,
        *,
        review_id: UUID,
        user_id: UUID,
        payload: ReviewCommentCreateRequest,
    ) -> ReviewCommentOut:
        review = await self._require_review(review_id)
        if payload.parent_id is not None:
            parent = await self.reviews.get_comment(payload.parent_id)
            if parent is None or parent.review_id != review_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="parent_id must belong to this review",
                )
        try:
            body = sanitize_required_text(payload.body, max_length=5000)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

        comment = await self.reviews.create_comment(
            review_id=review_id,
            user_id=user_id,
            body=body,
            parent_id=payload.parent_id,
        )
        await self.notifications.create_if_needed(
            recipient_id=review.user_id,
            actor_id=user_id,
            type=NotificationType.review_comment.value,
            payload={"review_id": str(review.id), "comment_id": str(comment.id)},
        )
        return await self._comment_to_out(comment, viewer_id=user_id)

    async def delete_comment(self, *, review_id: UUID, comment_id: UUID, user_id: UUID) -> None:
        await self._require_review(review_id)
        comment = await self.reviews.get_comment(comment_id)
        if comment is None or comment.review_id != review_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Comment not found")
        if comment.user_id != user_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not the comment owner")
        await self.reviews.delete_comment(comment_id)

    async def add_attachment(
        self,
        *,
        review_id: UUID,
        user_id: UUID,
        file: UploadFile,
    ) -> ReviewAttachmentOut:
        review = await self._require_review(review_id)
        if review.user_id != user_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not the review owner")

        uploaded = await self.storage.upload_image(file=file, folder=f"reviews/{review_id}")
        position = await self.reviews.next_attachment_position(review_id)
        attachment = await self.reviews.add_attachment(
            review_id=review_id,
            url=uploaded.url,
            mime_type=uploaded.mime_type,
            size_bytes=uploaded.size_bytes,
            position=position,
            storage_path=uploaded.storage_path,
        )
        return ReviewAttachmentOut(
            id=attachment.id,
            url=attachment.url,
            mime_type=attachment.mime_type,
            size_bytes=attachment.size_bytes,
            position=attachment.position,
        )

    async def delete_attachment(
        self,
        *,
        review_id: UUID,
        attachment_id: UUID,
        user_id: UUID,
    ) -> None:
        review = await self._require_review(review_id)
        if review.user_id != user_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not the review owner")
        attachment = await self.reviews.get_attachment(attachment_id)
        if attachment is None or attachment.review_id != review_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attachment not found")
        await self.storage.delete_object(attachment.storage_path)
        await self.reviews.delete_attachment(attachment_id)
