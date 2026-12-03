from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.schemas.stats import AchievementsResponse
from app.schemas.user import UserOut
from app.services.achievements import AchievementService

router = APIRouter(prefix="/achievements", tags=["achievements"])


@router.get("/me", response_model=AchievementsResponse)
async def get_my_achievements(
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> AchievementsResponse:
    service = AchievementService(db)
    return await service.list_for_user(user_id=current_user.id)
