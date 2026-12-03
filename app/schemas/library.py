from datetime import date
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.models.library import LibraryStatus
from app.schemas.game import GameListItem, LibraryEntryOut


class LibraryUpsertRequest(BaseModel):
    status: LibraryStatus
    notes: str | None = None
    hours_played: Decimal | None = Field(default=None, ge=0)
    started_at: date | None = None
    finished_at: date | None = None
    is_favorite: bool | None = None


class LibraryFavoritePatch(BaseModel):
    is_favorite: bool


class LibraryListResponse(BaseModel):
    count: int
    page: int
    page_size: int
    results: list[LibraryEntryOut]


class RatingUpsertRequest(BaseModel):
    score: Decimal = Field(..., ge=0, le=10)

    @field_validator("score")
    @classmethod
    def one_decimal(cls, value: Decimal) -> Decimal:
        quantized = value.quantize(Decimal("0.1"))
        if quantized < 0 or quantized > 10:
            raise ValueError("score must be between 0 and 10")
        return quantized


class FavoriteGamesUpdateRequest(BaseModel):
    game_ids: list[UUID] = Field(default_factory=list, max_length=10)


class FavoriteGamesResponse(BaseModel):
    games: list[GameListItem]
