from uuid import UUID

from fastapi import HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.sanitize import sanitize_plain_text, sanitize_required_text
from app.models.content import ActivityEventType, ListPrivacy
from app.models.social import NotificationType
from app.repositories.content import ActivityRepository, ListRepository
from app.repositories.game import GameRepository
from app.schemas.content import (
    ListCreateRequest,
    ListGameAddRequest,
    ListGameOut,
    ListGamesReorderRequest,
    ListListResponse,
    ListOut,
    ListSummaryOut,
    ListUpdateRequest,
)
from app.services.games import game_to_list_item
from app.services.notifications import NotificationService
from app.services.public_users import PublicUserLookup
from app.services.storage import StorageService


class ListService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.lists = ListRepository(session)
        self.games = GameRepository(session)
        self.activity = ActivityRepository(session)
        self.storage = StorageService()
        self.public_users = PublicUserLookup(session)
        self.notifications = NotificationService(session)

    async def _require_game(self, game_id: UUID):
        game = await self.games.get_by_id(game_id)
        if game is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=(
                    "Game not found in local catalog. Open the game detail endpoint first "
                    "so it is synced from RAWG, then retry with the local game UUID."
                ),
            )
        return game

    def _can_view(self, game_list, *, viewer_id: UUID | None) -> bool:
        if game_list.privacy == ListPrivacy.public.value:
            return True
        if game_list.privacy == ListPrivacy.unlisted.value:
            return True  # OK with direct link
        # private
        return viewer_id is not None and viewer_id == game_list.user_id

    async def _require_list(
        self,
        list_id: UUID,
        *,
        viewer_id: UUID | None = None,
        require_owner: bool = False,
        with_items: bool = True,
    ):
        game_list = await self.lists.get_by_id(list_id, with_items=with_items)
        if game_list is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="List not found")
        if require_owner:
            if viewer_id is None or game_list.user_id != viewer_id:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not the list owner")
            return game_list
        if not self._can_view(game_list, viewer_id=viewer_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="List not found")
        return game_list

    async def _summary(self, game_list, *, viewer_id: UUID | None = None) -> ListSummaryOut:
        likes_count = await self.lists.count_likes(game_list.id)
        games_count = await self.lists.count_games(game_list.id)
        liked_by_me = False
        if viewer_id is not None:
            liked_by_me = await self.lists.has_liked(list_id=game_list.id, user_id=viewer_id)
        owner = await self.public_users.brief(game_list.user_id)
        return ListSummaryOut(
            id=game_list.id,
            user_id=game_list.user_id,
            title=game_list.title,
            description=game_list.description,
            privacy=game_list.privacy,
            cover_url=game_list.cover_url,
            likes_count=likes_count,
            liked_by_me=liked_by_me,
            games_count=games_count,
            user=owner,
            created_at=game_list.created_at,
            updated_at=game_list.updated_at,
        )

    async def _to_out(self, game_list, *, viewer_id: UUID | None = None) -> ListOut:
        summary = await self._summary(game_list, viewer_id=viewer_id)
        items = game_list.items or []
        return ListOut(
            id=summary.id,
            user_id=summary.user_id,
            title=summary.title,
            description=summary.description,
            privacy=summary.privacy,
            cover_url=summary.cover_url,
            likes_count=summary.likes_count,
            liked_by_me=summary.liked_by_me,
            games_count=summary.games_count,
            items=[
                ListGameOut(
                    id=item.id,
                    game_id=item.game_id,
                    position=item.position,
                    item_comment=item.item_comment,
                    game=game_to_list_item(item.game) if item.game is not None else None,
                )
                for item in sorted(items, key=lambda i: i.position)
            ],
            user=summary.user,
            created_at=summary.created_at,
            updated_at=summary.updated_at,
        )

    async def create(self, *, user_id: UUID, payload: ListCreateRequest) -> ListOut:
        try:
            title = sanitize_required_text(payload.title, max_length=200)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        description = sanitize_plain_text(payload.description, max_length=5000)

        game_list = await self.lists.create(
            user_id=user_id,
            title=title,
            description=description,
            privacy=payload.privacy.value,
        )
        await self.activity.create(
            user_id=user_id,
            event_type=ActivityEventType.list_created.value,
            entity_type="list",
            entity_id=game_list.id,
        )
        return await self._to_out(game_list, viewer_id=user_id)

    async def list_lists(
        self,
        *,
        viewer_id: UUID | None = None,
        user_id: UUID | None = None,
        privacy: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> ListListResponse:
        page_size = min(max(page_size, 1), 50)
        lists, total = await self.lists.list_lists(
            viewer_id=viewer_id,
            user_id=user_id,
            privacy=privacy,
            page=page,
            page_size=page_size,
        )
        results = [await self._summary(item, viewer_id=viewer_id) for item in lists]
        return ListListResponse(count=total, page=page, page_size=page_size, results=results)

    async def get(self, *, list_id: UUID, viewer_id: UUID | None = None) -> ListOut:
        game_list = await self._require_list(list_id, viewer_id=viewer_id)
        return await self._to_out(game_list, viewer_id=viewer_id)

    async def update(
        self,
        *,
        list_id: UUID,
        user_id: UUID,
        payload: ListUpdateRequest,
    ) -> ListOut:
        game_list = await self._require_list(list_id, viewer_id=user_id, require_owner=True)
        if payload.title is not None:
            try:
                game_list.title = sanitize_required_text(payload.title, max_length=200)
            except ValueError as exc:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        if payload.description is not None:
            game_list.description = sanitize_plain_text(payload.description, max_length=5000)
        if payload.privacy is not None:
            game_list.privacy = payload.privacy.value
        await self.session.flush()
        game_list = await self._require_list(list_id, viewer_id=user_id, require_owner=True)
        return await self._to_out(game_list, viewer_id=user_id)

    async def delete(self, *, list_id: UUID, user_id: UUID) -> None:
        game_list = await self._require_list(
            list_id,
            viewer_id=user_id,
            require_owner=True,
            with_items=False,
        )
        await self.storage.delete_object(game_list.cover_storage_path)
        await self.lists.delete(list_id)

    async def add_game(
        self,
        *,
        list_id: UUID,
        user_id: UUID,
        payload: ListGameAddRequest,
    ) -> ListOut:
        await self._require_list(list_id, viewer_id=user_id, require_owner=True, with_items=False)
        await self._require_game(payload.game_id)
        existing = await self.lists.get_list_game(list_id=list_id, game_id=payload.game_id)
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Game already in this list",
            )
        comment = sanitize_plain_text(payload.item_comment, max_length=2000)
        position = await self.lists.next_game_position(list_id)
        await self.lists.add_game(
            list_id=list_id,
            game_id=payload.game_id,
            position=position,
            item_comment=comment,
        )
        return await self.get(list_id=list_id, viewer_id=user_id)

    async def reorder_games(
        self,
        *,
        list_id: UUID,
        user_id: UUID,
        payload: ListGamesReorderRequest,
    ) -> ListOut:
        game_list = await self._require_list(list_id, viewer_id=user_id, require_owner=True)
        current_ids = {item.game_id for item in (game_list.items or [])}
        if set(payload.game_ids) != current_ids:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="game_ids must include exactly the games currently in the list",
            )
        if len(payload.game_ids) != len(set(payload.game_ids)):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="game_ids must be unique",
            )
        by_game = {item.game_id: item for item in (game_list.items or [])}
        for index, game_id in enumerate(payload.game_ids):
            by_game[game_id].position = index
        await self.session.flush()
        return await self.get(list_id=list_id, viewer_id=user_id)

    async def remove_game(self, *, list_id: UUID, game_id: UUID, user_id: UUID) -> None:
        await self._require_list(list_id, viewer_id=user_id, require_owner=True, with_items=False)
        deleted = await self.lists.remove_game(list_id=list_id, game_id=game_id)
        if not deleted:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Game not in list")

    async def duplicate(self, *, list_id: UUID, user_id: UUID) -> ListOut:
        source = await self._require_list(list_id, viewer_id=user_id)
        new_list = await self.lists.create(
            user_id=user_id,
            title=f"{source.title} (copy)",
            description=source.description,
            privacy=ListPrivacy.private.value,
        )
        for item in sorted(source.items or [], key=lambda i: i.position):
            await self.lists.add_game(
                list_id=new_list.id,
                game_id=item.game_id,
                position=item.position,
                item_comment=item.item_comment,
            )
        await self.activity.create(
            user_id=user_id,
            event_type=ActivityEventType.list_created.value,
            entity_type="list",
            entity_id=new_list.id,
        )
        return await self.get(list_id=new_list.id, viewer_id=user_id)

    async def like(self, *, list_id: UUID, user_id: UUID) -> ListOut:
        game_list = await self._require_list(list_id, viewer_id=user_id)
        created = await self.lists.add_like(list_id=list_id, user_id=user_id)
        if created is not None:
            await self.notifications.create_if_needed(
                recipient_id=game_list.user_id,
                actor_id=user_id,
                type=NotificationType.list_like.value,
                payload={"list_id": str(game_list.id)},
            )
        return await self.get(list_id=list_id, viewer_id=user_id)

    async def unlike(self, *, list_id: UUID, user_id: UUID) -> None:
        await self._require_list(list_id, viewer_id=user_id)
        await self.lists.remove_like(list_id=list_id, user_id=user_id)

    async def upload_cover(
        self,
        *,
        list_id: UUID,
        user_id: UUID,
        file: UploadFile,
    ) -> ListOut:
        game_list = await self._require_list(
            list_id,
            viewer_id=user_id,
            require_owner=True,
            with_items=False,
        )
        uploaded = await self.storage.upload_image(file=file, folder=f"lists/{list_id}")
        if game_list.cover_storage_path:
            await self.storage.delete_object(game_list.cover_storage_path)
        game_list.cover_url = uploaded.url
        game_list.cover_storage_path = uploaded.storage_path
        await self.session.flush()
        return await self.get(list_id=list_id, viewer_id=user_id)
