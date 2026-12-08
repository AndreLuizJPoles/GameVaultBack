from datetime import date
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.game import Game
from app.repositories.game import GameRepository
from app.services.rawg import RawgService


def _detail_payload(*, rawg_id: int, slug: str, name: str) -> dict:
    return {
        "id": rawg_id,
        "slug": slug,
        "name": name,
        "description_raw": f"{name} is a story-driven action game.",
        "description": f"<p>{name} is a story-driven action game.</p>",
        "metacritic": 92,
        "released": "2013-09-17",
        "background_image": "https://media.rawg.io/media/games/20a/20aa03a10cda45239fe22d035c0ebe64.jpg",
        "genres": [
            {"id": 4, "name": "Action", "slug": "action"},
            {"id": 3, "name": "Adventure", "slug": "adventure"},
        ],
        "platforms": [
            {
                "platform": {"id": 4, "name": "PC", "slug": "pc"},
                "released_at": "2015-04-14",
            },
            {
                "platform": {"id": 187, "name": "PlayStation 5", "slug": "playstation5"},
                "released_at": "2022-03-15",
            },
        ],
        "tags": [
            {"id": 31, "name": "Singleplayer", "slug": "singleplayer", "language": "eng"},
            {"id": 7, "name": "Multiplayer", "slug": "multiplayer", "language": "eng"},
        ],
        "developers": [{"id": 3524, "name": "Rockstar North", "slug": "rockstar-north"}],
        "publishers": [{"id": 2155, "name": "Rockstar Games", "slug": "rockstar-games"}],
    }


def _screenshots() -> list[dict]:
    return [
        {
            "id": 1827223,
            "image": "https://media.rawg.io/media/screenshots/f95/f9518b1d99210c0cae21fc09e95b4e31.jpg",
            "width": 1920,
            "height": 1080,
            "is_deleted": False,
        }
    ]


def _movies() -> list[dict]:
    return [
        {
            "id": 16228,
            "name": "Launch Trailer",
            "preview": "https://media.rawg.io/media/movies/d8a/d8a61a3a12e52114afdbc28f2c813f5c.jpg",
            "data": {
                "480": "https://steamcdn-a.akamaihd.net/steam/apps/256693661/movie480.mp4",
                "max": "https://steamcdn-a.akamaihd.net/steam/apps/256693661/movie_max.mp4",
            },
        }
    ]


def _patch_rawg(monkeypatch: pytest.MonkeyPatch, payloads: dict[str, dict]) -> None:
    async def fake_detail(_self: RawgService, slug: str) -> dict:
        if slug not in payloads:
            raise RuntimeError("RAWG_API_KEY is not configured")
        return payloads[slug]

    async def fake_screenshots(_self: RawgService, _slug_or_id: str | int) -> list[dict]:
        return _screenshots()

    async def fake_movies(_self: RawgService, _slug_or_id: str | int) -> list[dict]:
        return _movies()

    monkeypatch.setattr(RawgService, "get_game_detail", fake_detail)
    monkeypatch.setattr(RawgService, "get_game_screenshots", fake_screenshots)
    monkeypatch.setattr(RawgService, "get_game_movies", fake_movies)


@pytest.mark.asyncio
async def test_game_detail_syncs_game_that_is_not_in_the_database(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    slug = "grand-theft-auto-v"
    _patch_rawg(
        monkeypatch,
        {slug: _detail_payload(rawg_id=3498, slug=slug, name="Grand Theft Auto V")},
    )

    first = await client.get(f"/api/v1/games/{slug}")
    assert first.status_code == 200, first.text
    body = first.json()
    assert body["slug"] == slug
    assert body["rawg_id"] == 3498
    assert body["description"] == "Grand Theft Auto V is a story-driven action game."
    assert {genre["slug"] for genre in body["genres"]} == {"action", "adventure"}
    assert {platform["slug"] for platform in body["platforms"]} == {"pc", "playstation5"}
    assert {tag["slug"] for tag in body["tags"]} == {"singleplayer", "multiplayer"}
    assert body["developers"][0]["slug"] == "rockstar-north"
    assert body["publishers"][0]["slug"] == "rockstar-games"
    assert body["screenshots"][0]["image_url"].endswith(".jpg")
    assert body["trailers"][0]["data_max"].endswith("movie_max.mp4")
    assert body["trailers"][0]["data_480"].endswith("movie480.mp4")
    assert body["id"] is not None

    second = await client.get(f"/api/v1/games/{slug}")
    assert second.status_code == 200, second.text
    assert second.json()["id"] == body["id"]
    assert len(second.json()["screenshots"]) == 1
    assert len(second.json()["trailers"]) == 1


@pytest.mark.asyncio
async def test_game_detail_refreshes_a_game_already_stored_locally(
    client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    slug = "portal-2"
    game = Game(
        id=uuid4(),
        rawg_id=4200,
        slug=slug,
        name="Portal 2",
        released_at=date(2011, 4, 18),
        metacritic=95,
    )
    db_session.add(game)
    await db_session.commit()

    _patch_rawg(
        monkeypatch,
        {slug: _detail_payload(rawg_id=4200, slug=slug, name="Portal 2")},
    )

    response = await client.get(f"/api/v1/games/{slug}")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["id"] == str(game.id)
    assert body["description"].startswith("Portal 2")
    assert body["screenshots"]
    assert body["genres"]


@pytest.mark.asyncio
async def test_game_detail_uses_local_row_when_rawg_is_not_configured(
    client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    slug = "local-only-game"
    game = Game(
        id=uuid4(),
        rawg_id=777001,
        slug=slug,
        name="Local Only",
        released_at=date(2020, 1, 1),
    )
    db_session.add(game)
    await db_session.commit()

    async def rawg_unavailable(_self: RawgService, _slug: str) -> dict:
        raise RuntimeError("RAWG_API_KEY is not configured")

    monkeypatch.setattr(RawgService, "get_game_detail", rawg_unavailable)

    synced = await client.get(f"/api/v1/games/{slug}")
    assert synced.status_code == 200, synced.text
    assert synced.json()["name"] == "Local Only"
    assert synced.json()["id"] == str(game.id)

    missing = await client.get("/api/v1/games/never-synced")
    assert missing.status_code == 503, missing.text


@pytest.mark.asyncio
async def test_game_detail_returns_existing_row_when_sync_hits_unique_rawg_id(
    client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    slug = "celeste"
    game = Game(
        id=uuid4(),
        rawg_id=5286,
        slug=slug,
        name="Celeste",
        released_at=date(2018, 1, 25),
        metacritic=94,
    )
    db_session.add(game)
    await db_session.commit()

    async def conflict(*_args: object, **_kwargs: object) -> Game:
        raise IntegrityError("INSERT", {}, Exception("duplicate key value violates unique constraint uq_games_rawg_id"))

    _patch_rawg(
        monkeypatch,
        {slug: _detail_payload(rawg_id=5286, slug=slug, name="Celeste")},
    )
    monkeypatch.setattr(GameRepository, "upsert_from_rawg", conflict)

    response = await client.get(f"/api/v1/games/{slug}")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["id"] == str(game.id)
    assert body["slug"] == slug
    assert body["name"] == "Celeste"
