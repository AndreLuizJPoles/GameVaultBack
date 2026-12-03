from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class PublicUserBrief(BaseModel):
    """Minimal public author/owner info for reviews, comments, lists, feed."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    username: str
    display_name: str | None = None
    avatar_url: str | None = None


class PrivacySettings(BaseModel):
    profile_public: bool = True
    show_library: bool = True
    show_ratings: bool = True
    show_lists: bool = True
    show_followers: bool = True


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    display_name: str | None = None
    bio: str | None = None
    avatar_url: str | None = None
    banner_url: str | None = None
    accent_color: str | None = None
    social_links: dict[str, Any] = Field(default_factory=dict)
    privacy_settings: PrivacySettings = Field(default_factory=PrivacySettings)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: EmailStr
    username: str
    is_active: bool
    profile: ProfileOut | None = None


class ProfileUpdateRequest(BaseModel):
    display_name: str | None = Field(default=None, max_length=100)
    bio: str | None = Field(default=None, max_length=2000)
    accent_color: str | None = Field(default=None, max_length=20)
    social_links: dict[str, Any] | None = None
    privacy_settings: PrivacySettings | None = None

    @field_validator("accent_color")
    @classmethod
    def validate_accent(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        if not cleaned.startswith("#") or len(cleaned) not in (4, 7):
            raise ValueError("accent_color must be a hex color like #fff or #ffffff")
        return cleaned


class PublicProfileOut(BaseModel):
    id: UUID
    username: str
    display_name: str | None = None
    bio: str | None = None
    avatar_url: str | None = None
    banner_url: str | None = None
    accent_color: str | None = None
    social_links: dict[str, Any] = Field(default_factory=dict)
    privacy_settings: PrivacySettings | None = None
    followers_count: int = 0
    following_count: int = 0
    is_following: bool = False
    is_own_profile: bool = False
