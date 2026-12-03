from fastapi import APIRouter, Depends, File, Query, Response, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_optional_current_user
from app.db.session import get_db
from app.schemas.content import ListListResponse, RankingListResponse, ReviewListResponse
from app.schemas.library import FavoriteGamesResponse, FavoriteGamesUpdateRequest, LibraryListResponse
from app.schemas.social import FollowListResponse
from app.schemas.user import ProfileUpdateRequest, PublicProfileOut, UserOut
from app.services.follows import FollowService
from app.services.library import LibraryService
from app.services.users import UsersService

router = APIRouter(prefix="/users", tags=["users"])


@router.patch("/me", response_model=UserOut)
async def patch_me(
    payload: ProfileUpdateRequest,
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UserOut:
    service = UsersService(db)
    return await service.update_me(user_id=current_user.id, payload=payload)


@router.post("/me/avatar", response_model=UserOut)
async def upload_my_avatar(
    file: UploadFile = File(...),
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UserOut:
    service = UsersService(db)
    return await service.upload_avatar(user_id=current_user.id, file=file)


@router.post("/me/banner", response_model=UserOut)
async def upload_my_banner(
    file: UploadFile = File(...),
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UserOut:
    service = UsersService(db)
    return await service.upload_banner(user_id=current_user.id, file=file)


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
async def delete_me(
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    service = UsersService(db)
    await service.soft_delete_me(user_id=current_user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me/favorite-games", response_model=FavoriteGamesResponse)
async def get_my_favorite_games(
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> FavoriteGamesResponse:
    service = LibraryService(db)
    return await service.get_favorite_games(user_id=current_user.id)


@router.put("/me/favorite-games", response_model=FavoriteGamesResponse)
async def put_my_favorite_games(
    payload: FavoriteGamesUpdateRequest,
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> FavoriteGamesResponse:
    service = LibraryService(db)
    return await service.set_favorite_games(user_id=current_user.id, payload=payload)


@router.get("/{username}", response_model=PublicProfileOut)
async def get_public_profile(
    username: str,
    current_user: UserOut | None = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_db),
) -> PublicProfileOut:
    service = UsersService(db)
    return await service.get_public_profile(
        username=username,
        viewer_id=current_user.id if current_user else None,
    )


@router.get("/{username}/library", response_model=LibraryListResponse)
async def get_public_library(
    username: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
    current_user: UserOut | None = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_db),
) -> LibraryListResponse:
    service = UsersService(db)
    return await service.get_public_library(
        username=username,
        viewer_id=current_user.id if current_user else None,
        page=page,
        page_size=page_size,
    )


@router.get("/{username}/reviews", response_model=ReviewListResponse)
async def get_public_reviews(
    username: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
    current_user: UserOut | None = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_db),
) -> ReviewListResponse:
    service = UsersService(db)
    return await service.get_public_reviews(
        username=username,
        viewer_id=current_user.id if current_user else None,
        page=page,
        page_size=page_size,
    )


@router.get("/{username}/lists", response_model=ListListResponse)
async def get_public_lists(
    username: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
    current_user: UserOut | None = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_db),
) -> ListListResponse:
    service = UsersService(db)
    return await service.get_public_lists(
        username=username,
        viewer_id=current_user.id if current_user else None,
        page=page,
        page_size=page_size,
    )


@router.get("/{username}/ratings", response_model=RankingListResponse)
async def get_public_ratings(
    username: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
    current_user: UserOut | None = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_db),
) -> RankingListResponse:
    service = UsersService(db)
    return await service.get_public_ratings(
        username=username,
        viewer_id=current_user.id if current_user else None,
        page=page,
        page_size=page_size,
    )


@router.get("/{username}/favorites", response_model=FavoriteGamesResponse)
async def get_public_favorites(
    username: str,
    current_user: UserOut | None = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_db),
) -> FavoriteGamesResponse:
    service = UsersService(db)
    return await service.get_public_favorites(
        username=username,
        viewer_id=current_user.id if current_user else None,
    )


@router.get("/{username}/followers", response_model=FollowListResponse)
async def get_followers(
    username: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
    current_user: UserOut | None = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_db),
) -> FollowListResponse:
    service = FollowService(db)
    return await service.list_followers(
        username=username,
        viewer_id=current_user.id if current_user else None,
        page=page,
        page_size=page_size,
    )


@router.get("/{username}/following", response_model=FollowListResponse)
async def get_following(
    username: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
    current_user: UserOut | None = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_db),
) -> FollowListResponse:
    service = FollowService(db)
    return await service.list_following(
        username=username,
        viewer_id=current_user.id if current_user else None,
        page=page,
        page_size=page_size,
    )
