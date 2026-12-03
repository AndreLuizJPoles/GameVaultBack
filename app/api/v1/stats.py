from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_optional_current_user
from app.db.session import get_db
from app.schemas.stats import UserStatsOut
from app.schemas.user import UserOut
from app.services.stats import StatsService

router = APIRouter(tags=["stats"])


@router.get("/stats/me", response_model=UserStatsOut)
async def get_my_stats(
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UserStatsOut:
    service = StatsService(db)
    return await service.get_my_stats(user_id=current_user.id)


@router.get("/users/{username}/stats", response_model=UserStatsOut)
async def get_user_stats(
    username: str,
    current_user: UserOut | None = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_db),
) -> UserStatsOut:
    service = StatsService(db)
    return await service.get_public_stats(
        username=username,
        viewer_id=current_user.id if current_user else None,
    )
