from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.schemas.social import FollowStatusOut
from app.schemas.user import UserOut
from app.services.follows import FollowService

router = APIRouter(prefix="/follows", tags=["follows"])


@router.get("/status/{username}", response_model=FollowStatusOut)
async def follow_status(
    username: str,
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> FollowStatusOut:
    service = FollowService(db)
    return await service.status(follower_id=current_user.id, username=username)


@router.post("/{username}", response_model=FollowStatusOut)
async def follow_user(
    username: str,
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> FollowStatusOut:
    service = FollowService(db)
    return await service.follow(follower_id=current_user.id, username=username)


@router.delete("/{username}", status_code=status.HTTP_204_NO_CONTENT)
async def unfollow_user(
    username: str,
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    service = FollowService(db)
    await service.unfollow(follower_id=current_user.id, username=username)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
