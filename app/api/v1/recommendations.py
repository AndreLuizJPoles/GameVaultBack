import redis.asyncio as redis
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.redis import redis_dependency
from app.db.session import get_db
from app.schemas.stats import RecommendationsResponse
from app.schemas.user import UserOut
from app.services.recommendations import RecommendationsService

router = APIRouter(prefix="/recommendations", tags=["recommendations"])


@router.get("/me", response_model=RecommendationsResponse)
async def get_my_recommendations(
    limit: int = Query(default=12, ge=1, le=40),
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    redis_client: redis.Redis = Depends(redis_dependency),
) -> RecommendationsResponse:
    service = RecommendationsService(db, redis_client)
    return await service.for_user(user_id=current_user.id, limit=limit)
