from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.stats import StatsRepository
from app.repositories.user import UserRepository
from app.schemas.stats import LibraryExportEntry, LibraryExportOut, LibraryExportRating


class ExportService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.stats = StatsRepository(session)
        self.users = UserRepository(session)

    async def export_library(self, *, user_id: UUID) -> LibraryExportOut:
        user = await self.users.get_by_id(user_id)
        username = user.username if user else str(user_id)
        library_rows = await self.stats.list_library_for_export(user_id)
        rating_rows = await self.stats.list_ratings_for_export(user_id)

        library = [
            LibraryExportEntry(
                game_id=entry.game_id,
                game_name=entry.game.name if entry.game else None,
                game_slug=entry.game.slug if entry.game else None,
                status=entry.status,
                notes=entry.notes,
                hours_played=entry.hours_played,
                started_at=entry.started_at.isoformat() if entry.started_at else None,
                finished_at=entry.finished_at.isoformat() if entry.finished_at else None,
                is_favorite=entry.is_favorite,
                updated_at=entry.updated_at.isoformat(),
            )
            for entry in library_rows
        ]
        ratings = [
            LibraryExportRating(
                game_id=rating.game_id,
                score=rating.score,
                updated_at=rating.updated_at.isoformat(),
            )
            for rating in rating_rows
        ]
        return LibraryExportOut(
            exported_at=datetime.now(UTC).isoformat(),
            user_id=user_id,
            username=username,
            library=library,
            ratings=ratings,
        )
