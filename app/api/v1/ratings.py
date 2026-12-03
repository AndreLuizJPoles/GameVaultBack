from uuid import UUID

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.schemas.game import RatingOut
from app.schemas.library import RatingUpsertRequest
from app.schemas.user import UserOut
from app.services.library import LibraryService

router = APIRouter(prefix="/ratings", tags=["ratings"])


@router.put("/{game_id}", response_model=RatingOut)
async def upsert_rating(
    game_id: UUID,
    payload: RatingUpsertRequest,
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> RatingOut:
    service = LibraryService(db)
    return await service.upsert_rating(user_id=current_user.id, game_id=game_id, payload=payload)


@router.get("/{game_id}", response_model=RatingOut)
async def get_rating(
    game_id: UUID,
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> RatingOut:
    service = LibraryService(db)
    return await service.get_rating(user_id=current_user.id, game_id=game_id)


@router.delete("/{game_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_rating(
    game_id: UUID,
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    service = LibraryService(db)
    await service.delete_rating(user_id=current_user.id, game_id=game_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
