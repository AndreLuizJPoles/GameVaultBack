from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.schemas.content import RankingListResponse
from app.schemas.user import UserOut
from app.services.ranking_api import RankingService

router = APIRouter(prefix="/rankings", tags=["rankings"])


@router.get("/games", response_model=RankingListResponse)
async def rank_games(
    genre: str | None = Query(default=None),
    platform: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
) -> RankingListResponse:
    service = RankingService(db)
    return await service.global_rankings(
        genre=genre,
        platform=platform,
        page=page,
        page_size=page_size,
    )


@router.get("/me", response_model=RankingListResponse)
async def my_rankings(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> RankingListResponse:
    service = RankingService(db)
    return await service.my_rankings(
        user_id=current_user.id,
        page=page,
        page_size=page_size,
    )
