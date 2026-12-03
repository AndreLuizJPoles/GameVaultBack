from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.library import LibraryStatus
from app.schemas.game import LibraryEntryOut
from app.schemas.library import LibraryFavoritePatch, LibraryListResponse, LibraryUpsertRequest
from app.schemas.user import UserOut
from app.services.export import ExportService
from app.services.library import LibraryService

router = APIRouter(prefix="/library", tags=["library"])


@router.get("/export")
async def export_library(
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> JSONResponse:
    service = ExportService(db)
    payload = await service.export_library(user_id=current_user.id)
    filename = f"gamevault-library-{current_user.username}.json"
    return JSONResponse(
        content=payload.model_dump(mode="json"),
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        media_type="application/json",
    )


@router.get("", response_model=LibraryListResponse)
async def list_library(
    status_filter: LibraryStatus | None = Query(default=None, alias="status"),
    is_favorite: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LibraryListResponse:
    service = LibraryService(db)
    return await service.list_library(
        user_id=current_user.id,
        status=status_filter.value if status_filter else None,
        is_favorite=is_favorite,
        page=page,
        page_size=page_size,
    )


@router.put("/{game_id}", response_model=LibraryEntryOut)
async def upsert_library_entry(
    game_id: UUID,
    payload: LibraryUpsertRequest,
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LibraryEntryOut:
    service = LibraryService(db)
    return await service.upsert_library(user_id=current_user.id, game_id=game_id, payload=payload)


@router.patch("/{game_id}/favorite", response_model=LibraryEntryOut)
async def patch_library_favorite(
    game_id: UUID,
    payload: LibraryFavoritePatch,
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LibraryEntryOut:
    service = LibraryService(db)
    return await service.patch_favorite(user_id=current_user.id, game_id=game_id, payload=payload)


@router.delete("/{game_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_library_entry(
    game_id: UUID,
    current_user: UserOut = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    service = LibraryService(db)
    await service.delete_library(user_id=current_user.id, game_id=game_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
