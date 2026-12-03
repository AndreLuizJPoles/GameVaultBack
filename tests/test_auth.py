import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_register_login_me(client: AsyncClient) -> None:
    register_payload = {
        "email": "player@example.com",
        "username": "player_one",
        "password": "securepass1",
        "display_name": "Player One",
    }
    register_response = await client.post("/api/v1/auth/register", json=register_payload)
    assert register_response.status_code == 200, register_response.text
    registered = register_response.json()
    assert registered["email"] == "player@example.com"
    assert registered["username"] == "player_one"
    assert registered["is_active"] is True
    assert registered["profile"]["display_name"] == "Player One"
    assert "access_token" in register_response.cookies
    assert "refresh_token" in register_response.cookies

    login_response = await client.post(
        "/api/v1/auth/login",
        json={"email_or_username": "player_one", "password": "securepass1"},
    )
    assert login_response.status_code == 200, login_response.text
    assert login_response.json()["username"] == "player_one"

    me_response = await client.get("/api/v1/auth/me")
    assert me_response.status_code == 200, me_response.text
    me = me_response.json()
    assert me["email"] == "player@example.com"
    assert me["profile"]["display_name"] == "Player One"


@pytest.mark.asyncio
async def test_login_invalid_credentials(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "other@example.com",
            "username": "other_user",
            "password": "securepass1",
        },
    )
    response = await client.post(
        "/api/v1/auth/login",
        json={"email_or_username": "other@example.com", "password": "wrong-password"},
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid credentials"
