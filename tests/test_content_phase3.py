from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.game import Game
from app.services.rankings import BAYESIAN_M, bayesian_score


async def _register(client: AsyncClient, *, suffix: str) -> dict:
    payload = {
        "email": f"content_{suffix}@example.com",
        "username": f"content_{suffix}",
        "password": "securepass1",
        "display_name": f"Content {suffix}",
    }
    response = await client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 200, response.text
    return response.json()


async def _create_game(
    db_session: AsyncSession,
    *,
    name: str = "Phase3 Game",
    rawg_id: int = 910001,
    slug: str = "phase3-game",
) -> Game:
    game = Game(
        id=uuid4(),
        rawg_id=rawg_id,
        slug=slug,
        name=name,
        released_at=date(2021, 5, 1),
        background_image=None,
        metacritic=80,
    )
    db_session.add(game)
    await db_session.commit()
    await db_session.refresh(game)
    return game


@pytest.mark.asyncio
async def test_review_uniqueness_per_user_game(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await _register(client, suffix="reviewer")
    game = await _create_game(db_session, rawg_id=910001, slug="review-unique-game")

    first = await client.post(
        "/api/v1/reviews",
        json={
            "game_id": str(game.id),
            "title": "Great",
            "body": "Really fun <script>alert(1)</script> campaign",
            "score": 8.5,
            "has_spoilers": False,
        },
    )
    assert first.status_code == 201, first.text
    body = first.json()
    assert body["user_id"] == user["id"]
    assert body["game_id"] == str(game.id)
    assert "<script>" not in body["body"]
    assert "alert" in body["body"] or "campaign" in body["body"]
    assert float(body["score"]) == 8.5

    rating = await client.get(f"/api/v1/ratings/{game.id}")
    assert rating.status_code == 200, rating.text
    assert float(rating.json()["score"]) == 8.5

    duplicate = await client.post(
        "/api/v1/reviews",
        json={
            "game_id": str(game.id),
            "body": "Second review should fail",
        },
    )
    assert duplicate.status_code == 409, duplicate.text


@pytest.mark.asyncio
async def test_list_privacy_private_hidden_from_other_user(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    owner = await _register(client, suffix="owner")
    create = await client.post(
        "/api/v1/lists",
        json={
            "title": "Secret backlog",
            "description": "Private only",
            "privacy": "private",
        },
    )
    assert create.status_code == 201, create.text
    list_id = create.json()["id"]
    assert create.json()["privacy"] == "private"
    assert create.json()["user_id"] == owner["id"]

    # Owner can see their private list
    own = await client.get(f"/api/v1/lists/{list_id}")
    assert own.status_code == 200, own.text

    own_listed = await client.get("/api/v1/lists", params={"user_id": owner["id"]})
    assert own_listed.status_code == 200
    assert any(item["id"] == list_id for item in own_listed.json()["results"])

    # Switch to another user
    await client.post("/api/v1/auth/logout")
    other = await _register(client, suffix="viewer")
    assert other["id"] != owner["id"]

    hidden = await client.get(f"/api/v1/lists/{list_id}")
    assert hidden.status_code == 404, hidden.text

    listed = await client.get("/api/v1/lists", params={"user_id": owner["id"]})
    assert listed.status_code == 200
    assert all(item["id"] != list_id for item in listed.json()["results"])


@pytest.mark.asyncio
async def test_bayesian_ranking_calculation() -> None:
    # C = 7.0, m = 10, R = 9.0, v = 10
    # score = (10/20)*9 + (10/20)*7 = 4.5 + 3.5 = 8.0
    score = bayesian_score(
        rating_count=10,
        rating_average=Decimal("9.0"),
        global_mean=Decimal("7.0"),
        m=BAYESIAN_M,
    )
    assert score == Decimal("8.0000")

    # Few votes should pull strongly toward C
    low_votes = bayesian_score(
        rating_count=1,
        rating_average=Decimal("10.0"),
        global_mean=Decimal("7.0"),
        m=BAYESIAN_M,
    )
    # (1/11)*10 + (10/11)*7 ≈ 0.9091 + 6.3636 = 7.2727
    assert low_votes == Decimal("7.2727")

    # Many votes should approach R
    many_votes = bayesian_score(
        rating_count=1000,
        rating_average=Decimal("9.0"),
        global_mean=Decimal("7.0"),
        m=BAYESIAN_M,
    )
    assert many_votes > Decimal("8.9")
    assert many_votes < Decimal("9.0")


@pytest.mark.asyncio
async def test_rankings_endpoint_uses_local_ratings(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await _register(client, suffix="ranker")
    game = await _create_game(db_session, rawg_id=910099, slug="ranked-game")

    rating = await client.put(f"/api/v1/ratings/{game.id}", json={"score": 9.0})
    assert rating.status_code == 200, rating.text

    response = await client.get("/api/v1/rankings/games")
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["m"] == BAYESIAN_M
    assert payload["count"] >= 1
    assert any(item["game_id"] == str(game.id) for item in payload["results"])

    mine = await client.get("/api/v1/rankings/me")
    assert mine.status_code == 200, mine.text
    assert mine.json()["count"] >= 1
