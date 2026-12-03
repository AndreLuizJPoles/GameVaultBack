from uuid import UUID

from fastapi import HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.privacy import can_view_section, is_profile_public, merge_privacy_settings
from app.core.sanitize import sanitize_plain_text
from app.repositories.social import FollowRepository
from app.repositories.user import UserRepository
from app.schemas.library import FavoriteGamesResponse, LibraryListResponse
from app.schemas.content import ListListResponse, ReviewListResponse
from app.schemas.user import (
    PrivacySettings,
    ProfileUpdateRequest,
    PublicProfileOut,
    UserOut,
)
from app.schemas.content import RankingListResponse
from app.services.auth import serialize_user
from app.services.library import LibraryService
from app.services.lists import ListService
from app.services.ranking_api import RankingService
from app.services.reviews import ReviewService
from app.services.storage import StorageService


class UsersService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.users = UserRepository(session)
        self.follows = FollowRepository(session)
        self.storage = StorageService()
        self.library = LibraryService(session)
        self.lists = ListService(session)
        self.reviews = ReviewService(session)
        self.rankings = RankingService(session)

    async def _require_by_username(self, username: str):
        user = await self.users.get_by_username(username)
        if user is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
        return user

    def _privacy(self, user) -> dict[str, bool]:
        return merge_privacy_settings(user.profile.privacy_settings if user.profile else None)

    def _ensure_profile_visible(self, *, user, viewer_id: UUID | None) -> dict[str, bool]:
        privacy = self._privacy(user)
        is_owner = viewer_id is not None and viewer_id == user.id
        if is_owner:
            return privacy
        if not is_profile_public(privacy):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
        return privacy

    def _ensure_section(
        self,
        *,
        user,
        viewer_id: UUID | None,
        section: str,
    ) -> None:
        privacy = self._ensure_profile_visible(user=user, viewer_id=viewer_id)
        is_owner = viewer_id is not None and viewer_id == user.id
        if not can_view_section(privacy=privacy, section=section, is_owner=is_owner):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    async def update_me(self, *, user_id: UUID, payload: ProfileUpdateRequest) -> UserOut:
        user = await self.users.get_by_id(user_id)
        if user is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")

        fields_set = payload.model_fields_set
        display_name = sanitize_plain_text(payload.display_name, max_length=100) if "display_name" in fields_set else None
        bio = sanitize_plain_text(payload.bio, max_length=2000) if "bio" in fields_set else None
        accent_color = payload.accent_color if "accent_color" in fields_set else None
        social_links = payload.social_links if "social_links" in fields_set else None
        privacy_settings = None
        if payload.privacy_settings is not None:
            existing = merge_privacy_settings(
                user.profile.privacy_settings if user.profile else None
            )
            # Only apply keys explicitly provided in the request body.
            raw = payload.privacy_settings.model_dump()
            provided = getattr(payload.privacy_settings, "model_fields_set", set())
            for key in provided:
                existing[key] = bool(raw[key])
            privacy_settings = existing

        user = await self.users.update_profile(
            user,
            display_name=display_name,
            bio=bio,
            accent_color=accent_color,
            social_links=social_links,
            privacy_settings=privacy_settings,
            update_display_name="display_name" in fields_set,
            update_bio="bio" in fields_set,
            update_accent_color="accent_color" in fields_set,
        )
        return serialize_user(user)

    async def upload_avatar(self, *, user_id: UUID, file: UploadFile) -> UserOut:
        user = await self.users.get_by_id(user_id)
        if user is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
        uploaded = await self.storage.upload_image(file=file, folder=f"avatars/{user_id}")
        if user.profile and user.profile.avatar_url:
            # Best-effort: we only store URL publicly; path is reconstructed from upload.
            pass
        if user.profile is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Profile missing")
        old_path = None
        if user.profile.avatar_url and "/avatars/" in user.profile.avatar_url:
            # Not tracking storage_path on profile; skip remote delete.
            old_path = None
        await self.storage.delete_object(old_path)
        user.profile.avatar_url = uploaded.url
        await self.session.flush()
        user = await self.users.get_by_id(user_id)
        return serialize_user(user)  # type: ignore[arg-type]

    async def upload_banner(self, *, user_id: UUID, file: UploadFile) -> UserOut:
        user = await self.users.get_by_id(user_id)
        if user is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
        uploaded = await self.storage.upload_image(file=file, folder=f"banners/{user_id}")
        if user.profile is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Profile missing")
        user.profile.banner_url = uploaded.url
        await self.session.flush()
        user = await self.users.get_by_id(user_id)
        return serialize_user(user)  # type: ignore[arg-type]

    async def soft_delete_me(self, *, user_id: UUID) -> None:
        user = await self.users.get_by_id(user_id)
        if user is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
        await self.users.soft_delete(user)

    async def get_public_profile(
        self,
        *,
        username: str,
        viewer_id: UUID | None = None,
    ) -> PublicProfileOut:
        user = await self._require_by_username(username)
        privacy = self._ensure_profile_visible(user=user, viewer_id=viewer_id)
        is_owner = viewer_id is not None and viewer_id == user.id
        profile = user.profile
        followers_count = 0
        following_count = 0
        if can_view_section(privacy=privacy, section="followers", is_owner=is_owner):
            followers_count = await self.follows.count_followers(user.id)
            following_count = await self.follows.count_following(user.id)

        is_following = False
        if viewer_id is not None and not is_owner:
            is_following = await self.follows.is_following(
                follower_id=viewer_id,
                following_id=user.id,
            )

        return PublicProfileOut(
            id=user.id,
            username=user.username,
            display_name=profile.display_name if profile else None,
            bio=profile.bio if profile else None,
            avatar_url=profile.avatar_url if profile else None,
            banner_url=profile.banner_url if profile else None,
            accent_color=profile.accent_color if profile else None,
            social_links=(profile.social_links or {}) if profile else {},
            privacy_settings=PrivacySettings(**privacy) if is_owner else None,
            followers_count=followers_count,
            following_count=following_count,
            is_following=is_following,
            is_own_profile=is_owner,
        )

    async def get_public_library(
        self,
        *,
        username: str,
        viewer_id: UUID | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> LibraryListResponse:
        user = await self._require_by_username(username)
        self._ensure_section(user=user, viewer_id=viewer_id, section="library")
        return await self.library.list_library(
            user_id=user.id,
            page=page,
            page_size=page_size,
        )

    async def get_public_reviews(
        self,
        *,
        username: str,
        viewer_id: UUID | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> ReviewListResponse:
        user = await self._require_by_username(username)
        self._ensure_profile_visible(user=user, viewer_id=viewer_id)
        return await self.reviews.list_reviews(
            viewer_id=viewer_id,
            user_id=user.id,
            page=page,
            page_size=page_size,
        )

    async def get_public_lists(
        self,
        *,
        username: str,
        viewer_id: UUID | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> ListListResponse:
        user = await self._require_by_username(username)
        self._ensure_section(user=user, viewer_id=viewer_id, section="lists")
        return await self.lists.list_lists(
            viewer_id=viewer_id,
            user_id=user.id,
            page=page,
            page_size=page_size,
        )

    async def get_public_ratings(
        self,
        *,
        username: str,
        viewer_id: UUID | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> RankingListResponse:
        user = await self._require_by_username(username)
        self._ensure_section(user=user, viewer_id=viewer_id, section="ratings")
        return await self.rankings.my_rankings(user_id=user.id, page=page, page_size=page_size)

    async def get_public_favorites(
        self,
        *,
        username: str,
        viewer_id: UUID | None = None,
    ) -> FavoriteGamesResponse:
        user = await self._require_by_username(username)
        self._ensure_section(user=user, viewer_id=viewer_id, section="ratings")
        return await self.library.get_favorite_games(user_id=user.id)
