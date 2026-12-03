"""phase2 catalog ratings library favorites

Revision ID: 20260322_0002
Revises: 20260322_0001
Create Date: 2026-03-22 00:10:00
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20260322_0002"
down_revision: Union[str, None] = "20260322_0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "tags",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("rawg_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("slug", sa.String(length=120), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tags")),
        sa.UniqueConstraint("rawg_id", name=op.f("uq_tags_rawg_id")),
        sa.UniqueConstraint("slug", name=op.f("uq_tags_slug")),
    )
    op.create_index(op.f("ix_tags_rawg_id"), "tags", ["rawg_id"], unique=False)

    op.create_table(
        "developers",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("rawg_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("slug", sa.String(length=220), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_developers")),
        sa.UniqueConstraint("rawg_id", name=op.f("uq_developers_rawg_id")),
        sa.UniqueConstraint("slug", name=op.f("uq_developers_slug")),
    )
    op.create_index(op.f("ix_developers_rawg_id"), "developers", ["rawg_id"], unique=False)

    op.create_table(
        "publishers",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("rawg_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("slug", sa.String(length=220), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_publishers")),
        sa.UniqueConstraint("rawg_id", name=op.f("uq_publishers_rawg_id")),
        sa.UniqueConstraint("slug", name=op.f("uq_publishers_slug")),
    )
    op.create_index(op.f("ix_publishers_rawg_id"), "publishers", ["rawg_id"], unique=False)

    op.create_table(
        "game_tags",
        sa.Column("game_id", sa.Uuid(), nullable=False),
        sa.Column("tag_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(["game_id"], ["games.id"], name=op.f("fk_game_tags_game_id_games"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["tag_id"], ["tags.id"], name=op.f("fk_game_tags_tag_id_tags"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("game_id", "tag_id", name=op.f("pk_game_tags")),
    )

    op.create_table(
        "game_developers",
        sa.Column("game_id", sa.Uuid(), nullable=False),
        sa.Column("developer_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["game_id"], ["games.id"], name=op.f("fk_game_developers_game_id_games"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["developer_id"],
            ["developers.id"],
            name=op.f("fk_game_developers_developer_id_developers"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("game_id", "developer_id", name=op.f("pk_game_developers")),
    )

    op.create_table(
        "game_publishers",
        sa.Column("game_id", sa.Uuid(), nullable=False),
        sa.Column("publisher_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["game_id"], ["games.id"], name=op.f("fk_game_publishers_game_id_games"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["publisher_id"],
            ["publishers.id"],
            name=op.f("fk_game_publishers_publisher_id_publishers"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("game_id", "publisher_id", name=op.f("pk_game_publishers")),
    )

    op.create_table(
        "game_screenshots",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("game_id", sa.Uuid(), nullable=False),
        sa.Column("rawg_id", sa.Integer(), nullable=True),
        sa.Column("image_url", sa.String(length=500), nullable=False),
        sa.Column("width", sa.Integer(), nullable=True),
        sa.Column("height", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["game_id"], ["games.id"], name=op.f("fk_game_screenshots_game_id_games"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_game_screenshots")),
    )
    op.create_index(op.f("ix_game_screenshots_game_id"), "game_screenshots", ["game_id"], unique=False)

    op.create_table(
        "game_trailers",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("game_id", sa.Uuid(), nullable=False),
        sa.Column("rawg_id", sa.Integer(), nullable=True),
        sa.Column("name", sa.String(length=255), nullable=True),
        sa.Column("preview_image", sa.String(length=500), nullable=True),
        sa.Column("data_max", sa.String(length=500), nullable=True),
        sa.Column("data_480", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["game_id"], ["games.id"], name=op.f("fk_game_trailers_game_id_games"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_game_trailers")),
    )
    op.create_index(op.f("ix_game_trailers_game_id"), "game_trailers", ["game_id"], unique=False)

    op.create_table(
        "user_game_library",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("game_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("hours_played", sa.Numeric(precision=8, scale=1), nullable=True),
        sa.Column("started_at", sa.Date(), nullable=True),
        sa.Column("finished_at", sa.Date(), nullable=True),
        sa.Column("is_favorite", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "status IN ('wishlist', 'playing', 'paused', 'abandoned', 'finished', 'completed_100')",
            name=op.f("ck_user_game_library_status"),
        ),
        sa.ForeignKeyConstraint(
            ["game_id"], ["games.id"], name=op.f("fk_user_game_library_game_id_games"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_user_game_library_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_game_library")),
        sa.UniqueConstraint("user_id", "game_id", name=op.f("uq_user_game_library_user_id_game_id")),
    )
    op.create_index(op.f("ix_user_game_library_user_id"), "user_game_library", ["user_id"], unique=False)
    op.create_index(op.f("ix_user_game_library_game_id"), "user_game_library", ["game_id"], unique=False)

    op.create_table(
        "ratings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("game_id", sa.Uuid(), nullable=False),
        sa.Column("score", sa.Numeric(precision=3, scale=1), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("score >= 0 AND score <= 10", name=op.f("ck_ratings_score_range")),
        sa.ForeignKeyConstraint(["game_id"], ["games.id"], name=op.f("fk_ratings_game_id_games"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_ratings_user_id_users"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ratings")),
        sa.UniqueConstraint("user_id", "game_id", name=op.f("uq_ratings_user_id_game_id")),
    )
    op.create_index(op.f("ix_ratings_user_id"), "ratings", ["user_id"], unique=False)
    op.create_index(op.f("ix_ratings_game_id"), "ratings", ["game_id"], unique=False)

    op.create_table(
        "user_favorite_games",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("game_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["game_id"], ["games.id"], name=op.f("fk_user_favorite_games_game_id_games"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_user_favorite_games_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_favorite_games")),
        sa.UniqueConstraint("user_id", "game_id", name=op.f("uq_user_favorite_games_user_id_game_id")),
        sa.UniqueConstraint("user_id", "position", name=op.f("uq_user_favorite_games_user_id_position")),
    )
    op.create_index(op.f("ix_user_favorite_games_user_id"), "user_favorite_games", ["user_id"], unique=False)
    op.create_index(op.f("ix_user_favorite_games_game_id"), "user_favorite_games", ["game_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_user_favorite_games_game_id"), table_name="user_favorite_games")
    op.drop_index(op.f("ix_user_favorite_games_user_id"), table_name="user_favorite_games")
    op.drop_table("user_favorite_games")
    op.drop_index(op.f("ix_ratings_game_id"), table_name="ratings")
    op.drop_index(op.f("ix_ratings_user_id"), table_name="ratings")
    op.drop_table("ratings")
    op.drop_index(op.f("ix_user_game_library_game_id"), table_name="user_game_library")
    op.drop_index(op.f("ix_user_game_library_user_id"), table_name="user_game_library")
    op.drop_table("user_game_library")
    op.drop_index(op.f("ix_game_trailers_game_id"), table_name="game_trailers")
    op.drop_table("game_trailers")
    op.drop_index(op.f("ix_game_screenshots_game_id"), table_name="game_screenshots")
    op.drop_table("game_screenshots")
    op.drop_table("game_publishers")
    op.drop_table("game_developers")
    op.drop_table("game_tags")
    op.drop_index(op.f("ix_publishers_rawg_id"), table_name="publishers")
    op.drop_table("publishers")
    op.drop_index(op.f("ix_developers_rawg_id"), table_name="developers")
    op.drop_table("developers")
    op.drop_index(op.f("ix_tags_rawg_id"), table_name="tags")
    op.drop_table("tags")
