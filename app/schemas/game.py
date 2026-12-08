from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_serializer


class GenreOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID | int | None = None
    name: str
    slug: str


class PlatformOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID | int | None = None
    name: str
    slug: str


class TagOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID | int | None = None
    name: str
    slug: str


class CompanyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID | int | None = None
    name: str
    slug: str


class ScreenshotOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID | None = None
    image_url: str
    width: int | None = None
    height: int | None = None


class TrailerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID | None = None
    name: str | None = None
    preview_image: str | None = None
    data_max: str | None = None
    data_480: str | None = None


class GameListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID | None = None
    rawg_id: int
    slug: str
    name: str
    background_image: str | None = None
    released_at: date | str | None = None
    metacritic: int | None = None
    genres: list[GenreOut] = Field(default_factory=list)
    platforms: list[PlatformOut] = Field(default_factory=list)


class RatingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    game_id: UUID
    score: Decimal
    updated_at: datetime

    @field_serializer("score")
    def serialize_score(self, value: Decimal) -> float:
        return float(value)


class LibraryEntryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    game_id: UUID
    game: GameListItem | None = None
    status: str
    notes: str | None = None
    hours_played: Decimal | None = None
    started_at: date | None = None
    finished_at: date | None = None
    is_favorite: bool
    updated_at: datetime


class GameDetail(GameListItem):
    description: str | None = None
    synced_at: datetime | None = None
    tags: list[TagOut] = Field(default_factory=list)
    developers: list[CompanyOut] = Field(default_factory=list)
    publishers: list[CompanyOut] = Field(default_factory=list)
    screenshots: list[ScreenshotOut] = Field(default_factory=list)
    trailers: list[TrailerOut] = Field(default_factory=list)
    my_rating: RatingOut | None = None
    library_entry: LibraryEntryOut | None = None
    is_favorite: bool | None = None


class GameSearchResponse(BaseModel):
    count: int
    page: int
    page_size: int | None = None
    results: list[GameListItem]


class RatingsSummary(BaseModel):
    game_id: UUID
    count: int
    average: Decimal | None = None

    @field_serializer("average")
    def serialize_average(self, value: Decimal | None) -> float | None:
        if value is None:
            return None
        return float(value)


class DiscoverSection(BaseModel):
    key: str
    title: str
    items: list[GameListItem]


class DiscoverResponse(BaseModel):
    sections: list[DiscoverSection]
