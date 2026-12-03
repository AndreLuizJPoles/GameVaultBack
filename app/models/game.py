from datetime import date, datetime
from uuid import UUID, uuid4

from sqlalchemy import Column, Date, DateTime, ForeignKey, Integer, String, Table, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin

game_genres = Table(
    "game_genres",
    Base.metadata,
    Column("game_id", Uuid(as_uuid=True), ForeignKey("games.id", ondelete="CASCADE"), primary_key=True),
    Column("genre_id", Uuid(as_uuid=True), ForeignKey("genres.id", ondelete="CASCADE"), primary_key=True),
)

game_platforms = Table(
    "game_platforms",
    Base.metadata,
    Column("game_id", Uuid(as_uuid=True), ForeignKey("games.id", ondelete="CASCADE"), primary_key=True),
    Column(
        "platform_id",
        Uuid(as_uuid=True),
        ForeignKey("platforms.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)

game_tags = Table(
    "game_tags",
    Base.metadata,
    Column("game_id", Uuid(as_uuid=True), ForeignKey("games.id", ondelete="CASCADE"), primary_key=True),
    Column("tag_id", Uuid(as_uuid=True), ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True),
)

game_developers = Table(
    "game_developers",
    Base.metadata,
    Column("game_id", Uuid(as_uuid=True), ForeignKey("games.id", ondelete="CASCADE"), primary_key=True),
    Column(
        "developer_id",
        Uuid(as_uuid=True),
        ForeignKey("developers.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)

game_publishers = Table(
    "game_publishers",
    Base.metadata,
    Column("game_id", Uuid(as_uuid=True), ForeignKey("games.id", ondelete="CASCADE"), primary_key=True),
    Column(
        "publisher_id",
        Uuid(as_uuid=True),
        ForeignKey("publishers.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)


class Genre(Base, TimestampMixin):
    __tablename__ = "genres"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    rawg_id: Mapped[int] = mapped_column(Integer, unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)

    games: Mapped[list["Game"]] = relationship(
        secondary=game_genres,
        back_populates="genres",
    )


class Platform(Base, TimestampMixin):
    __tablename__ = "platforms"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    rawg_id: Mapped[int] = mapped_column(Integer, unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)

    games: Mapped[list["Game"]] = relationship(
        secondary=game_platforms,
        back_populates="platforms",
    )


class Tag(Base, TimestampMixin):
    __tablename__ = "tags"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    rawg_id: Mapped[int] = mapped_column(Integer, unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)

    games: Mapped[list["Game"]] = relationship(
        secondary=game_tags,
        back_populates="tags",
    )


class Developer(Base, TimestampMixin):
    __tablename__ = "developers"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    rawg_id: Mapped[int] = mapped_column(Integer, unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(220), unique=True, nullable=False)

    games: Mapped[list["Game"]] = relationship(
        secondary=game_developers,
        back_populates="developers",
    )


class Publisher(Base, TimestampMixin):
    __tablename__ = "publishers"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    rawg_id: Mapped[int] = mapped_column(Integer, unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(220), unique=True, nullable=False)

    games: Mapped[list["Game"]] = relationship(
        secondary=game_publishers,
        back_populates="publishers",
    )


class GameScreenshot(Base, TimestampMixin):
    __tablename__ = "game_screenshots"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    game_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("games.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    rawg_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    image_url: Mapped[str] = mapped_column(String(500), nullable=False)
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)

    game: Mapped["Game"] = relationship(back_populates="screenshots")


class GameTrailer(Base, TimestampMixin):
    __tablename__ = "game_trailers"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    game_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("games.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    rawg_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    preview_image: Mapped[str | None] = mapped_column(String(500), nullable=True)
    data_max: Mapped[str | None] = mapped_column(String(500), nullable=True)
    data_480: Mapped[str | None] = mapped_column(String(500), nullable=True)

    game: Mapped["Game"] = relationship(back_populates="trailers")


class Game(Base, TimestampMixin):
    __tablename__ = "games"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    rawg_id: Mapped[int] = mapped_column(Integer, unique=True, nullable=False, index=True)
    slug: Mapped[str] = mapped_column(String(200), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    released_at: Mapped[date | None] = mapped_column(Date, nullable=True)
    background_image: Mapped[str | None] = mapped_column(String(500), nullable=True)
    metacritic: Mapped[int | None] = mapped_column(Integer, nullable=True)
    synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    genres: Mapped[list[Genre]] = relationship(
        secondary=game_genres,
        back_populates="games",
        lazy="selectin",
    )
    platforms: Mapped[list[Platform]] = relationship(
        secondary=game_platforms,
        back_populates="games",
        lazy="selectin",
    )
    tags: Mapped[list[Tag]] = relationship(
        secondary=game_tags,
        back_populates="games",
        lazy="selectin",
    )
    developers: Mapped[list[Developer]] = relationship(
        secondary=game_developers,
        back_populates="games",
        lazy="selectin",
    )
    publishers: Mapped[list[Publisher]] = relationship(
        secondary=game_publishers,
        back_populates="games",
        lazy="selectin",
    )
    screenshots: Mapped[list[GameScreenshot]] = relationship(
        back_populates="game",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    trailers: Mapped[list[GameTrailer]] = relationship(
        back_populates="game",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
