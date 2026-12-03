from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.user import PublicUserBrief


class FollowStatusOut(BaseModel):
    following: bool


class FollowUserOut(BaseModel):
    id: UUID
    username: str
    display_name: str | None = None
    avatar_url: str | None = None


class FollowListResponse(BaseModel):
    count: int
    page: int
    page_size: int
    results: list[FollowUserOut]


class ActivityEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    type: str
    actor_id: UUID
    actor: PublicUserBrief | None = None
    entity_type: str
    entity_id: UUID
    payload: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class FeedListResponse(BaseModel):
    count: int
    page: int
    page_size: int
    results: list[ActivityEventOut]


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    type: str
    actor_id: UUID | None = None
    actor: PublicUserBrief | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    read_at: datetime | None = None
    created_at: datetime


class NotificationListResponse(BaseModel):
    count: int
    page: int
    page_size: int
    results: list[NotificationOut]


class UnreadCountOut(BaseModel):
    count: int
