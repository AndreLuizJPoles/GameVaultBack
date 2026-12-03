from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.game import GameListItem


class GenreBreakdownItem(BaseModel):
    name: str
    slug: str
    count: int


class UserStatsOut(BaseModel):
    library_by_status: dict[str, int] = Field(default_factory=dict)
    library_total: int = 0
    ratings_count: int = 0
    ratings_average: Decimal | None = None
    reviews_count: int = 0
    lists_count: int = 0
    followers_count: int = 0
    following_count: int = 0
    hours_played_sum: Decimal = Decimal("0.0")
    genre_breakdown: list[GenreBreakdownItem] = Field(default_factory=list)


class RecommendationItem(GameListItem):
    reason: str


class RecommendationsResponse(BaseModel):
    results: list[RecommendationItem] = Field(default_factory=list)


class AchievementDefinitionOut(BaseModel):
    key: str
    title: str
    description: str
    unlocked: bool
    unlocked_at: str | None = None


class AchievementsResponse(BaseModel):
    results: list[AchievementDefinitionOut] = Field(default_factory=list)


class LibraryExportRating(BaseModel):
    game_id: UUID
    score: Decimal
    updated_at: str


class LibraryExportEntry(BaseModel):
    game_id: UUID
    game_name: str | None = None
    game_slug: str | None = None
    status: str
    notes: str | None = None
    hours_played: Decimal | None = None
    started_at: str | None = None
    finished_at: str | None = None
    is_favorite: bool
    updated_at: str


class LibraryExportOut(BaseModel):
    exported_at: str
    user_id: UUID
    username: str
    library: list[LibraryExportEntry] = Field(default_factory=list)
    ratings: list[LibraryExportRating] = Field(default_factory=list)
