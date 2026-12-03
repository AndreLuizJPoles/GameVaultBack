from datetime import date
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.game import Game
from app.models.library import LibraryStatus


async def _register(client: AsyncClient, *, suffix: str) -> dict:
    payload = {
        "email": f"social_{suffix}@example.com",
        "username": f"social_{suffix}",
        "password": "securepass1",
        "display_name": f"Social {suffix}",
    }
    response = await client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 200, response.text
    return response.json()


async def _create_game(
    db_session: AsyncSession,
    *,
    name: str = "Social Game",
    rawg_id: int = 920001,
    slug: str = "social-game",
) -> Game:
    game = Game(
        id=uuid4(),
        rawg_id=rawg_id,
        slug=slug,
        name=name,
        released_at=date(2022, 1, 1),
        background_image=None,
        metacritic=75,
    )
    db_session.add(game)
    await db_session.commit()
    await db_session.refresh(game)
    return game


@pytest.mark.asyncio
async def test_follow_self_rejected(client: AsyncClient) -> None:
    user = await _register(client, suffix="self")
    response = await client.post(f"/api/v1/follows/{user['username']}")
    assert response.status_code == 400, response.text
    assert "yourself" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_private_library_hidden_from_other_user(client: AsyncClient, db_session: AsyncSession) -> None:
    owner = await _register(client, suffix="libowner")
    game = await _create_game(db_session, rawg_id=920010, slug="private-lib-game")

    upsert = await client.put(
        f"/api/v1/library/{game.id}",
        json={"status": LibraryStatus.playing.value},
    )
    assert upsert.status_code == 200, upsert.text

    privacy = await client.patch(
        "/api/v1/users/me",
        json={"privacy_settings": {"profile_public": True, "show_library": False}},
    )
    assert privacy.status_code == 200, privacy.text
    assert privacy.json()["profile"]["privacy_settings"]["show_library"] is False

    await client.post("/api/v1/auth/logout")
    await _register(client, suffix="libviewer")

    hidden = await client.get(f"/api/v1/users/{owner['username']}/library")
    assert hidden.status_code == 404, hidden.text


@pytest.mark.asyncio
async def test_notification_created_on_follow(client: AsyncClient) -> None:
    followee = await _register(client, suffix="followee")
    await client.post("/api/v1/auth/logout")
    follower = await _register(client, suffix="follower")

    follow = await client.post(f"/api/v1/follows/{followee['username']}")
    assert follow.status_code == 200, follow.text
    assert follow.json()["following"] is True

    status = await client.get(f"/api/v1/follows/status/{followee['username']}")
    assert status.status_code == 200
    assert status.json()["following"] is True

    await client.post("/api/v1/auth/logout")
    login = await client.post(
        "/api/v1/auth/login",
        json={"email_or_username": followee["username"], "password": "securepass1"},
    )
    assert login.status_code == 200, login.text

    notifications = await client.get("/api/v1/notifications")
    assert notifications.status_code == 200, notifications.text
    body = notifications.json()
    assert body["count"] >= 1
    assert any(item["type"] == "follow" for item in body["results"])
    assert any(item["actor_id"] == follower["id"] for item in body["results"])

    unread = await client.get("/api/v1/notifications/unread-count")
    assert unread.status_code == 200
    assert unread.json()["count"] >= 1


@pytest.mark.asyncio
async def test_feed_returns_followed_activity(client: AsyncClient, db_session: AsyncSession) -> None:
    author = await _register(client, suffix="author")
    game = await _create_game(db_session, rawg_id=920020, slug="feed-activity-game")

    review = await client.post(
        "/api/v1/reviews",
        json={"game_id": str(game.id), "body": "Feed review body", "score": 9.0},
    )
    assert review.status_code == 201, review.text
    assert review.json()["author"] is not None
    assert review.json()["author"]["username"] == author["username"]
    assert review.json()["author"]["display_name"] == author["profile"]["display_name"]

    await client.post("/api/v1/auth/logout")
    viewer = await _register(client, suffix="viewerfeed")

    follow = await client.post(f"/api/v1/follows/{author['username']}")
    assert follow.status_code == 200, follow.text

    feed = await client.get("/api/v1/feed")
    assert feed.status_code == 200, feed.text
    body = feed.json()
    assert body["count"] >= 1
    types = {item["type"] for item in body["results"]}
    assert "review_created" in types
    actors = {item["actor_id"] for item in body["results"]}
    assert author["id"] in actors or viewer["id"] in actors


@pytest.mark.asyncio
async def test_review_and_list_include_author_user(client: AsyncClient, db_session: AsyncSession) -> None:
    user = await _register(client, suffix="authorfields")
    game = await _create_game(db_session, rawg_id=920030, slug="author-fields-game")

    review = await client.post(
        "/api/v1/reviews",
        json={"game_id": str(game.id), "body": "Author field check"},
    )
    assert review.status_code == 201, review.text
    author = review.json()["author"]
    assert author["id"] == user["id"]
    assert author["username"] == user["username"]
    assert "display_name" in author
    assert "avatar_url" in author

    created_list = await client.post(
        "/api/v1/lists",
        json={"title": "Public list", "privacy": "public"},
    )
    assert created_list.status_code == 201, created_list.text
    owner = created_list.json()["user"]
    assert owner is not None
    assert owner["id"] == user["id"]
    assert owner["username"] == user["username"]

    comment = await client.post(
        f"/api/v1/reviews/{review.json()['id']}/comments",
        json={"body": "Nice review"},
    )
    assert comment.status_code == 201, comment.text
    assert comment.json()["author"]["username"] == user["username"]
