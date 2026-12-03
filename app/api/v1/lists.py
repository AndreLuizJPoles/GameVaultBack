from uuid import UUID

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_optional_current_user
from app.db.session import get_db
from app.models.content import ListPrivacy
from app.schemas.content import (
    ListCreateRequest,
    ListGameAddRequest,
    ListGamesReorderRequest,
    ListListResponse,
    ListOut,
    ListUpdateRequest,
)
from app.schemas.user import UserOut
from app.services.lists import ListService

router = APIRouter(prefix="/lists", tags=["lists"])


@router.post("", response_model=ListOut, status_code=status.HTTP_201_CREATED)
async def create_list(
    payload: ListCreateRequest,
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ListOut:
    service = ListService(db)
    return await service.create(user_id=current_user.id, payload=payload)


@router.get("", response_model=ListListResponse)
async def list_lists(
    user_id: UUID | None = Query(default=None),
    privacy: ListPrivacy | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
    current_user: UserOut | None = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_db),
) -> ListListResponse:
    service = ListService(db)
    return await service.list_lists(
        viewer_id=current_user.id if current_user else None,
        user_id=user_id,
        privacy=privacy.value if privacy else None,
        page=page,
        page_size=page_size,
    )


@router.get("/{list_id}", response_model=ListOut)
async def get_list(
    list_id: UUID,
    current_user: UserOut | None = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_db),
) -> ListOut:
    service = ListService(db)
    return await service.get(
        list_id=list_id,
        viewer_id=current_user.id if current_user else None,
    )


@router.patch("/{list_id}", response_model=ListOut)
async def update_list(
    list_id: UUID,
    payload: ListUpdateRequest,
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ListOut:
    service = ListService(db)
    return await service.update(list_id=list_id, user_id=current_user.id, payload=payload)


@router.delete("/{list_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_list(
    list_id: UUID,
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    service = ListService(db)
    await service.delete(list_id=list_id, user_id=current_user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{list_id}/games", response_model=ListOut)
async def add_list_game(
    list_id: UUID,
    payload: ListGameAddRequest,
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ListOut:
    service = ListService(db)
    return await service.add_game(list_id=list_id, user_id=current_user.id, payload=payload)


@router.patch("/{list_id}/games/reorder", response_model=ListOut)
async def reorder_list_games(
    list_id: UUID,
    payload: ListGamesReorderRequest,
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ListOut:
    service = ListService(db)
    return await service.reorder_games(
        list_id=list_id,
        user_id=current_user.id,
        payload=payload,
    )


@router.delete("/{list_id}/games/{game_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_list_game(
    list_id: UUID,
    game_id: UUID,
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    service = ListService(db)
    await service.remove_game(list_id=list_id, game_id=game_id, user_id=current_user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{list_id}/duplicate", response_model=ListOut, status_code=status.HTTP_201_CREATED)
async def duplicate_list(
    list_id: UUID,
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ListOut:
    service = ListService(db)
    return await service.duplicate(list_id=list_id, user_id=current_user.id)


@router.post("/{list_id}/like", response_model=ListOut)
async def like_list(
    list_id: UUID,
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ListOut:
    service = ListService(db)
    return await service.like(list_id=list_id, user_id=current_user.id)


@router.delete("/{list_id}/like", status_code=status.HTTP_204_NO_CONTENT)
async def unlike_list(
    list_id: UUID,
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    service = ListService(db)
    await service.unlike(list_id=list_id, user_id=current_user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{list_id}/cover", response_model=ListOut)
async def upload_list_cover(
    list_id: UUID,
    file: UploadFile = File(...),
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ListOut:
    service = ListService(db)
    return await service.upload_cover(list_id=list_id, user_id=current_user.id, file=file)
