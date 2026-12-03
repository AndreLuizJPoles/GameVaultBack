import enum
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class LibraryStatus(str, enum.Enum):
    wishlist = "wishlist"
    playing = "playing"
    paused = "paused"
    abandoned = "abandoned"
    finished = "finished"
    completed_100 = "completed_100"


class UserGameLibrary(Base, TimestampMixin):
    __tablename__ = "user_game_library"
    __table_args__ = (
        UniqueConstraint("user_id", "game_id", name="uq_user_game_library_user_id_game_id"),
        CheckConstraint(
            "status IN ('wishlist', 'playing', 'paused', 'abandoned', 'finished', 'completed_100')",
            name="status",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    game_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("games.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default=LibraryStatus.wishlist.value)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    hours_played: Mapped[Decimal | None] = mapped_column(Numeric(8, 1), nullable=True)
    started_at: Mapped[date | None] = mapped_column(Date, nullable=True)
    finished_at: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_favorite: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    game: Mapped["Game"] = relationship(lazy="selectin")  # noqa: F821


class Rating(Base, TimestampMixin):
    __tablename__ = "ratings"
    __table_args__ = (
        UniqueConstraint("user_id", "game_id", name="uq_ratings_user_id_game_id"),
        CheckConstraint("score >= 0 AND score <= 10", name="score_range"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    game_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("games.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    score: Mapped[Decimal] = mapped_column(Numeric(3, 1), nullable=False)

    game: Mapped["Game"] = relationship(lazy="selectin")  # noqa: F821


class UserFavoriteGame(Base, TimestampMixin):
    __tablename__ = "user_favorite_games"
    __table_args__ = (
        UniqueConstraint("user_id", "game_id", name="uq_user_favorite_games_user_id_game_id"),
        UniqueConstraint("user_id", "position", name="uq_user_favorite_games_user_id_position"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    game_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("games.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)

    game: Mapped["Game"] = relationship(lazy="selectin")  # noqa: F821
