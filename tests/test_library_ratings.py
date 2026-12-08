from datetime import date
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.game import Game


async def _register(client: AsyncClient, *, suffix: str = "one") -> dict:
    payload = {
        "email": f"player_{suffix}@example.com",
        "username": f"player_{suffix}",
        "password": "securepass1",
        "display_name": f"Player {suffix}",
    }
    response = await client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 200, response.text
    return response.json()


async def _create_game(
    db_session: AsyncSession,
    *,
    name: str = "Test Game",
    rawg_id: int = 900001,
    slug: str = "test-game",
) -> Game:
    game = Game(
        id=uuid4(),
        rawg_id=rawg_id,
        slug=slug,
        name=name,
        released_at=date(2020, 1, 1),
        background_image=None,
        metacritic=85,
    )
    db_session.add(game)
    await db_session.commit()
    await db_session.refresh(game)
    return game


@pytest.mark.asyncio
async def test_rating_upsert_uniqueness(client: AsyncClient, db_session: AsyncSession) -> None:
    await _register(client, suffix="rater")
    game = await _create_game(db_session, rawg_id=900001, slug="rating-game")

    first = await client.put(f"/api/v1/ratings/{game.id}", json={"score": 8.5})
    assert first.status_code == 200, first.text
    assert isinstance(first.json()["score"], float)
    assert first.json()["score"] == 8.5
    assert first.json()["game_id"] == str(game.id)

    second = await client.put(f"/api/v1/ratings/{game.id}", json={"score": 9.0})
    assert second.status_code == 200, second.text
    assert float(second.json()["score"]) == 9.0

    current = await client.get(f"/api/v1/ratings/{game.id}")
    assert current.status_code == 200, current.text
    assert float(current.json()["score"]) == 9.0

    summary = await client.get(f"/api/v1/games/{game.slug}/ratings/summary")
    assert summary.status_code == 200, summary.text
    body = summary.json()
    assert body["count"] == 1
    assert isinstance(body["average"], float)
    assert body["average"] == 9.0

    deleted = await client.delete(f"/api/v1/ratings/{game.id}")
    assert deleted.status_code == 204

    missing = await client.get(f"/api/v1/ratings/{game.id}")
    assert missing.status_code == 404


@pytest.mark.asyncio
async def test_library_status_update(client: AsyncClient, db_session: AsyncSession) -> None:
    await _register(client, suffix="library")
    game = await _create_game(db_session, name="Library Game", rawg_id=900002, slug="library-game")

    create_response = await client.put(
        f"/api/v1/library/{game.id}",
        json={
            "status": "wishlist",
            "notes": "Want to play",
            "is_favorite": True,
        },
    )
    assert create_response.status_code == 200, create_response.text
    created = create_response.json()
    assert created["status"] == "wishlist"
    assert created["is_favorite"] is True
    assert created["game_id"] == str(game.id)

    update_response = await client.put(
        f"/api/v1/library/{game.id}",
        json={
            "status": "playing",
            "notes": "Mid campaign",
            "hours_played": 12.5,
            "started_at": "2026-01-10",
            "is_favorite": True,
        },
    )
    assert update_response.status_code == 200, update_response.text
    updated = update_response.json()
    assert updated["status"] == "playing"
    assert float(updated["hours_played"]) == 12.5
    assert updated["notes"] == "Mid campaign"

    favorite_patch = await client.patch(
        f"/api/v1/library/{game.id}/favorite",
        json={"is_favorite": False},
    )
    assert favorite_patch.status_code == 200, favorite_patch.text
    assert favorite_patch.json()["is_favorite"] is False

    listed = await client.get("/api/v1/library", params={"status": "playing"})
    assert listed.status_code == 200, listed.text
    listed_body = listed.json()
    assert listed_body["count"] == 1
    assert listed_body["results"][0]["status"] == "playing"

    deleted = await client.delete(f"/api/v1/library/{game.id}")
    assert deleted.status_code == 204

    empty = await client.get("/api/v1/library")
    assert empty.status_code == 200
    assert empty.json()["count"] == 0


@pytest.mark.asyncio
async def test_rating_requires_synced_game(client: AsyncClient) -> None:
    await _register(client, suffix="missing")
    missing_id = uuid4()
    response = await client.put(f"/api/v1/ratings/{missing_id}", json={"score": 7})
    assert response.status_code == 404
    assert "synced" in response.json()["detail"].lower() or "not found" in response.json()["detail"].lower()
