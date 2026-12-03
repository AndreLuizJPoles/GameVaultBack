from datetime import date
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.game import Game, Genre
from app.models.library import LibraryStatus


async def _register(client: AsyncClient, *, suffix: str) -> dict:
    payload = {
        "email": f"phase5_{suffix}@example.com",
        "username": f"phase5_{suffix}",
        "password": "securepass1",
        "display_name": f"Phase5 {suffix}",
    }
    response = await client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 200, response.text
    return response.json()


async def _create_game(
    db_session: AsyncSession,
    *,
    name: str,
    rawg_id: int,
    slug: str,
    metacritic: int = 80,
    genres: list[Genre] | None = None,
) -> Game:
    game = Game(
        id=uuid4(),
        rawg_id=rawg_id,
        slug=slug,
        name=name,
        released_at=date(2021, 6, 1),
        background_image=None,
        metacritic=metacritic,
    )
    if genres:
        game.genres = list(genres)
    db_session.add(game)
    await db_session.commit()
    await db_session.refresh(game)
    return game


async def _create_genre(
    db_session: AsyncSession,
    *,
    name: str = "Action",
    slug: str = "action",
    rawg_id: int = 4,
) -> Genre:
    genre = Genre(id=uuid4(), rawg_id=rawg_id, name=name, slug=slug)
    db_session.add(genre)
    await db_session.commit()
    await db_session.refresh(genre)
    return genre


@pytest.mark.asyncio
async def test_stats_me_counts(client: AsyncClient, db_session: AsyncSession) -> None:
    await _register(client, suffix="stats")
    genre = await _create_genre(db_session)
    game_a = await _create_game(
        db_session,
        name="Stats Game A",
        rawg_id=950001,
        slug="stats-game-a",
        genres=[genre],
    )
    game_b = await _create_game(
        db_session,
        name="Stats Game B",
        rawg_id=950002,
        slug="stats-game-b",
        genres=[genre],
    )

    lib_a = await client.put(
        f"/api/v1/library/{game_a.id}",
        json={"status": LibraryStatus.playing.value, "hours_played": 12.5},
    )
    assert lib_a.status_code == 200, lib_a.text
    lib_b = await client.put(
        f"/api/v1/library/{game_b.id}",
        json={"status": LibraryStatus.wishlist.value, "hours_played": 1.0},
    )
    assert lib_b.status_code == 200, lib_b.text

    rating = await client.put(f"/api/v1/ratings/{game_a.id}", json={"score": 8.0})
    assert rating.status_code == 200, rating.text

    stats = await client.get("/api/v1/stats/me")
    assert stats.status_code == 200, stats.text
    body = stats.json()
    assert body["library_total"] == 2
    assert body["library_by_status"]["playing"] == 1
    assert body["library_by_status"]["wishlist"] == 1
    assert body["ratings_count"] == 1
    assert float(body["ratings_average"]) == 8.0
    assert float(body["hours_played_sum"]) == 13.5
    assert body["reviews_count"] == 0
    assert body["lists_count"] == 0
    assert isinstance(body["genre_breakdown"], list)
    assert any(item["slug"] == "action" and item["count"] >= 1 for item in body["genre_breakdown"])


@pytest.mark.asyncio
async def test_public_stats_respects_privacy(client: AsyncClient) -> None:
    owner = await _register(client, suffix="privstats")
    privacy = await client.patch(
        "/api/v1/users/me",
        json={"privacy_settings": {"profile_public": False}},
    )
    assert privacy.status_code == 200, privacy.text

    own_stats = await client.get(f"/api/v1/users/{owner['username']}/stats")
    assert own_stats.status_code == 200, own_stats.text

    await client.post("/api/v1/auth/logout")
    await _register(client, suffix="viewerstats")
    hidden = await client.get(f"/api/v1/users/{owner['username']}/stats")
    assert hidden.status_code == 404, hidden.text


@pytest.mark.asyncio
async def test_recommendations_popular_fallback(client: AsyncClient, db_session: AsyncSession) -> None:
    await _register(client, suffix="recs")
    await _create_game(
        db_session,
        name="Hot Game One",
        rawg_id=950101,
        slug="hot-game-one",
        metacritic=95,
    )
    await _create_game(
        db_session,
        name="Hot Game Two",
        rawg_id=950102,
        slug="hot-game-two",
        metacritic=90,
    )

    response = await client.get("/api/v1/recommendations/me")
    assert response.status_code == 200, response.text
    body = response.json()
    assert len(body["results"]) >= 1
    assert all(item["reason"] == "Em alta" for item in body["results"])
    assert all("name" in item and "rawg_id" in item for item in body["results"])


@pytest.mark.asyncio
async def test_achievement_first_rating_unlock(client: AsyncClient, db_session: AsyncSession) -> None:
    await _register(client, suffix="achieve")
    before = await client.get("/api/v1/achievements/me")
    assert before.status_code == 200, before.text
    by_key = {item["key"]: item for item in before.json()["results"]}
    assert "first_rating" in by_key
    assert by_key["first_rating"]["unlocked"] is False
    assert by_key["first_rating"]["unlocked_at"] is None

    game = await _create_game(
        db_session,
        name="Achieve Game",
        rawg_id=950201,
        slug="achieve-game",
    )
    rating = await client.put(f"/api/v1/ratings/{game.id}", json={"score": 7.5})
    assert rating.status_code == 200, rating.text

    after = await client.get("/api/v1/achievements/me")
    assert after.status_code == 200, after.text
    by_key_after = {item["key"]: item for item in after.json()["results"]}
    assert by_key_after["first_rating"]["unlocked"] is True
    assert by_key_after["first_rating"]["unlocked_at"] is not None
    assert by_key_after["ratings_10"]["unlocked"] is False


@pytest.mark.asyncio
async def test_library_export_shape(client: AsyncClient, db_session: AsyncSession) -> None:
    user = await _register(client, suffix="export")
    game = await _create_game(
        db_session,
        name="Export Game",
        rawg_id=950301,
        slug="export-game",
    )
    lib = await client.put(
        f"/api/v1/library/{game.id}",
        json={
            "status": LibraryStatus.finished.value,
            "hours_played": 20.0,
            "notes": "Great",
            "is_favorite": True,
        },
    )
    assert lib.status_code == 200, lib.text
    rating = await client.put(f"/api/v1/ratings/{game.id}", json={"score": 9.0})
    assert rating.status_code == 200, rating.text

    response = await client.get("/api/v1/library/export")
    assert response.status_code == 200, response.text
    assert "attachment" in response.headers.get("content-disposition", "").lower()
    assert user["username"] in response.headers.get("content-disposition", "")

    body = response.json()
    assert body["username"] == user["username"]
    assert "exported_at" in body
    assert isinstance(body["library"], list) and len(body["library"]) == 1
    assert body["library"][0]["game_id"] == str(game.id)
    assert body["library"][0]["status"] == LibraryStatus.finished.value
    assert body["library"][0]["game_name"] == "Export Game"
    assert isinstance(body["ratings"], list) and len(body["ratings"]) == 1
    assert float(body["ratings"][0]["score"]) == 9.0
