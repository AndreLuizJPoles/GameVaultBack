from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.content import ListPrivacy
from app.schemas.game import GameListItem
from app.schemas.user import PublicUserBrief


class ReviewCreateRequest(BaseModel):
    game_id: UUID
    title: str | None = Field(default=None, max_length=200)
    body: str = Field(..., min_length=1, max_length=20000)
    score: Decimal | None = Field(default=None, ge=0, le=10)
    has_spoilers: bool = False

    @field_validator("score")
    @classmethod
    def one_decimal(cls, value: Decimal | None) -> Decimal | None:
        if value is None:
            return None
        quantized = value.quantize(Decimal("0.1"))
        if quantized < 0 or quantized > 10:
            raise ValueError("score must be between 0 and 10")
        return quantized


class ReviewUpdateRequest(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    body: str | None = Field(default=None, min_length=1, max_length=20000)
    score: Decimal | None = Field(default=None, ge=0, le=10)
    has_spoilers: bool | None = None

    @field_validator("score")
    @classmethod
    def one_decimal(cls, value: Decimal | None) -> Decimal | None:
        if value is None:
            return None
        quantized = value.quantize(Decimal("0.1"))
        if quantized < 0 or quantized > 10:
            raise ValueError("score must be between 0 and 10")
        return quantized


class ReviewAttachmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    url: str
    mime_type: str
    size_bytes: int
    position: int


class ReviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    game_id: UUID
    title: str | None = None
    body: str
    score: Decimal | None = None
    has_spoilers: bool
    likes_count: int = 0
    comments_count: int = 0
    saves_count: int = 0
    liked_by_me: bool = False
    saved_by_me: bool = False
    attachments: list[ReviewAttachmentOut] = Field(default_factory=list)
    game: GameListItem | None = None
    author: PublicUserBrief | None = None
    created_at: datetime
    updated_at: datetime


class ReviewListResponse(BaseModel):
    count: int
    page: int
    page_size: int
    results: list[ReviewOut]


class ReviewCommentCreateRequest(BaseModel):
    body: str = Field(..., min_length=1, max_length=5000)
    parent_id: UUID | None = None


class ReviewCommentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    review_id: UUID
    user_id: UUID
    parent_id: UUID | None = None
    body: str
    likes_count: int = 0
    liked_by_me: bool = False
    author: PublicUserBrief | None = None
    created_at: datetime
    updated_at: datetime


class ReviewCommentListResponse(BaseModel):
    count: int
    page: int
    page_size: int
    results: list[ReviewCommentOut]


class ListCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    privacy: ListPrivacy = ListPrivacy.private


class ListUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    privacy: ListPrivacy | None = None


class ListGameAddRequest(BaseModel):
    game_id: UUID
    item_comment: str | None = Field(default=None, max_length=2000)


class ListGamesReorderRequest(BaseModel):
    game_ids: list[UUID] = Field(..., min_length=1)


class ListGameOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    game_id: UUID
    position: int
    item_comment: str | None = None
    game: GameListItem | None = None


class ListOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    title: str
    description: str | None = None
    privacy: str
    cover_url: str | None = None
    likes_count: int = 0
    liked_by_me: bool = False
    games_count: int = 0
    items: list[ListGameOut] = Field(default_factory=list)
    user: PublicUserBrief | None = None
    created_at: datetime
    updated_at: datetime


class ListSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    title: str
    description: str | None = None
    privacy: str
    cover_url: str | None = None
    likes_count: int = 0
    liked_by_me: bool = False
    games_count: int = 0
    user: PublicUserBrief | None = None
    created_at: datetime
    updated_at: datetime


class ListListResponse(BaseModel):
    count: int
    page: int
    page_size: int
    results: list[ListSummaryOut]


class RankingItem(BaseModel):
    game_id: UUID
    game: GameListItem | None = None
    rating_count: int
    rating_average: Decimal
    bayesian_score: Decimal
    rank: int


class RankingListResponse(BaseModel):
    count: int
    page: int
    page_size: int
    m: int
    global_mean: Decimal | None
    results: list[RankingItem]
