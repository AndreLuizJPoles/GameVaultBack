from uuid import UUID

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_optional_current_user
from app.db.session import get_db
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
from app.schemas.user import UserOut
from app.services.reviews import ReviewService

router = APIRouter(prefix="/reviews", tags=["reviews"])


@router.post("", response_model=ReviewOut, status_code=status.HTTP_201_CREATED)
async def create_review(
    payload: ReviewCreateRequest,
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ReviewOut:
    service = ReviewService(db)
    return await service.create(user_id=current_user.id, payload=payload)


@router.get("", response_model=ReviewListResponse)
async def list_reviews(
    game_id: UUID | None = Query(default=None),
    user_id: UUID | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
    current_user: UserOut | None = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_db),
) -> ReviewListResponse:
    service = ReviewService(db)
    return await service.list_reviews(
        viewer_id=current_user.id if current_user else None,
        game_id=game_id,
        user_id=user_id,
        page=page,
        page_size=page_size,
    )


@router.get("/{review_id}", response_model=ReviewOut)
async def get_review(
    review_id: UUID,
    current_user: UserOut | None = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_db),
) -> ReviewOut:
    service = ReviewService(db)
    return await service.get(
        review_id=review_id,
        viewer_id=current_user.id if current_user else None,
    )


@router.patch("/{review_id}", response_model=ReviewOut)
async def update_review(
    review_id: UUID,
    payload: ReviewUpdateRequest,
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ReviewOut:
    service = ReviewService(db)
    return await service.update(review_id=review_id, user_id=current_user.id, payload=payload)


@router.delete("/{review_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_review(
    review_id: UUID,
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    service = ReviewService(db)
    await service.delete(review_id=review_id, user_id=current_user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{review_id}/like", response_model=ReviewOut)
async def like_review(
    review_id: UUID,
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ReviewOut:
    service = ReviewService(db)
    return await service.like(review_id=review_id, user_id=current_user.id)


@router.delete("/{review_id}/like", status_code=status.HTTP_204_NO_CONTENT)
async def unlike_review(
    review_id: UUID,
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    service = ReviewService(db)
    await service.unlike(review_id=review_id, user_id=current_user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{review_id}/save", response_model=ReviewOut)
async def save_review(
    review_id: UUID,
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ReviewOut:
    service = ReviewService(db)
    return await service.save(review_id=review_id, user_id=current_user.id)


@router.delete("/{review_id}/save", status_code=status.HTTP_204_NO_CONTENT)
async def unsave_review(
    review_id: UUID,
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    service = ReviewService(db)
    await service.unsave(review_id=review_id, user_id=current_user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{review_id}/comments", response_model=ReviewCommentListResponse)
async def list_review_comments(
    review_id: UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    current_user: UserOut | None = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_db),
) -> ReviewCommentListResponse:
    service = ReviewService(db)
    return await service.list_comments(
        review_id=review_id,
        viewer_id=current_user.id if current_user else None,
        page=page,
        page_size=page_size,
    )


@router.post(
    "/{review_id}/comments",
    response_model=ReviewCommentOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_review_comment(
    review_id: UUID,
    payload: ReviewCommentCreateRequest,
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ReviewCommentOut:
    service = ReviewService(db)
    return await service.add_comment(
        review_id=review_id,
        user_id=current_user.id,
        payload=payload,
    )


@router.delete(
    "/{review_id}/comments/{comment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_review_comment(
    review_id: UUID,
    comment_id: UUID,
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    service = ReviewService(db)
    await service.delete_comment(
        review_id=review_id,
        comment_id=comment_id,
        user_id=current_user.id,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{review_id}/attachments",
    response_model=ReviewAttachmentOut,
    status_code=status.HTTP_201_CREATED,
)
async def upload_review_attachment(
    review_id: UUID,
    file: UploadFile = File(...),
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ReviewAttachmentOut:
    service = ReviewService(db)
    return await service.add_attachment(
        review_id=review_id,
        user_id=current_user.id,
        file=file,
    )


@router.delete(
    "/{review_id}/attachments/{attachment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_review_attachment(
    review_id: UUID,
    attachment_id: UUID,
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    service = ReviewService(db)
    await service.delete_attachment(
        review_id=review_id,
        attachment_id=attachment_id,
        user_id=current_user.id,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
