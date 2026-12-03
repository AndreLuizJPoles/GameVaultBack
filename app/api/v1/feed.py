from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.schemas.social import FeedListResponse
from app.schemas.user import UserOut
from app.services.feed import FeedService

router = APIRouter(prefix="/feed", tags=["feed"])


@router.get("", response_model=FeedListResponse)
async def get_feed(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> FeedListResponse:
    service = FeedService(db)
    return await service.get_feed(user_id=current_user.id, page=page, page_size=page_size)
