import asyncio
import json
import logging
from typing import Any

import httpx
import redis.asyncio as redis

from app.core.config import get_settings

logger = logging.getLogger(__name__)

SEARCH_TTL_SECONDS = 60 * 60
DETAIL_TTL_SECONDS = 60 * 60 * 24
LIST_TTL_SECONDS = 60 * 30
DISCOVER_TTL_SECONDS = 60 * 30
META_TTL_SECONDS = 60 * 60 * 12


class RawgService:
    def __init__(self, redis_client: redis.Redis) -> None:
        self.redis = redis_client
        self.settings = get_settings()

    def _require_api_key(self) -> str:
        if not self.settings.rawg_api_key:
            raise RuntimeError("RAWG_API_KEY is not configured")
        return self.settings.rawg_api_key

    async def _request_with_retry(
        self,
        client: httpx.AsyncClient,
        method: str,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        max_attempts: int = 3,
    ) -> dict[str, Any]:
        last_error: Exception | None = None
        for attempt in range(1, max_attempts + 1):
            try:
                response = await client.request(method, url, params=params, timeout=15.0)
                if response.status_code >= 500:
                    raise httpx.HTTPStatusError(
                        f"RAWG server error {response.status_code}",
                        request=response.request,
                        response=response,
                    )
                response.raise_for_status()
                return response.json()
            except (httpx.HTTPError, httpx.TimeoutException) as exc:
                last_error = exc
                logger.warning("RAWG request failed attempt=%s error=%s", attempt, exc)
                if attempt < max_attempts:
                    await asyncio.sleep(0.5 * (2 ** (attempt - 1)))
        assert last_error is not None
        raise last_error

    async def search_games(self, *, query: str, page: int = 1) -> dict[str, Any]:
        return await self.list_games(search=query, page=page, page_size=20)

    async def list_games(
        self,
        *,
        search: str | None = None,
        genres: str | None = None,
        platforms: str | None = None,
        ordering: str | None = None,
        page: int = 1,
        page_size: int = 20,
        dates: str | None = None,
    ) -> dict[str, Any]:
        cache_key = (
            "rawg:list:"
            f"{(search or '').lower()}:"
            f"{genres or ''}:"
            f"{platforms or ''}:"
            f"{ordering or ''}:"
            f"{dates or ''}:"
            f"{page}:{page_size}"
        )
        cached = await self.redis.get(cache_key)
        if cached:
            return json.loads(cached)

        api_key = self._require_api_key()
        params: dict[str, Any] = {
            "key": api_key,
            "page": page,
            "page_size": page_size,
        }
        if search:
            params["search"] = search
        if genres:
            params["genres"] = genres
        if platforms:
            params["platforms"] = platforms
        if ordering:
            params["ordering"] = ordering
        if dates:
            params["dates"] = dates

        async with httpx.AsyncClient(base_url=self.settings.rawg_base_url) as client:
            data = await self._request_with_retry(client, "GET", "/games", params=params)

        await self.redis.set(cache_key, json.dumps(data), ex=LIST_TTL_SECONDS)
        return data

    async def get_game_detail(self, slug: str) -> dict[str, Any]:
        cache_key = f"rawg:detail:{slug}"
        cached = await self.redis.get(cache_key)
        if cached:
            return json.loads(cached)

        api_key = self._require_api_key()
        params = {"key": api_key}
        async with httpx.AsyncClient(base_url=self.settings.rawg_base_url) as client:
            data = await self._request_with_retry(client, "GET", f"/games/{slug}", params=params)

        await self.redis.set(cache_key, json.dumps(data), ex=DETAIL_TTL_SECONDS)
        return data

    async def get_game_screenshots(self, slug_or_id: str | int) -> list[dict[str, Any]]:
        cache_key = f"rawg:screenshots:{slug_or_id}"
        cached = await self.redis.get(cache_key)
        if cached:
            return json.loads(cached)

        api_key = self._require_api_key()
        params = {"key": api_key, "page_size": 20}
        async with httpx.AsyncClient(base_url=self.settings.rawg_base_url) as client:
            data = await self._request_with_retry(
                client, "GET", f"/games/{slug_or_id}/screenshots", params=params
            )
        results = data.get("results") or []
        await self.redis.set(cache_key, json.dumps(results), ex=DETAIL_TTL_SECONDS)
        return results

    async def get_game_movies(self, slug_or_id: str | int) -> list[dict[str, Any]]:
        cache_key = f"rawg:movies:{slug_or_id}"
        cached = await self.redis.get(cache_key)
        if cached:
            return json.loads(cached)

        api_key = self._require_api_key()
        params = {"key": api_key}
        async with httpx.AsyncClient(base_url=self.settings.rawg_base_url) as client:
            data = await self._request_with_retry(
                client, "GET", f"/games/{slug_or_id}/movies", params=params
            )
        results = data.get("results") or []
        await self.redis.set(cache_key, json.dumps(results), ex=DETAIL_TTL_SECONDS)
        return results

    async def list_genres(self) -> dict[str, Any]:
        cache_key = "rawg:genres"
        cached = await self.redis.get(cache_key)
        if cached:
            return json.loads(cached)

        api_key = self._require_api_key()
        params = {"key": api_key, "page_size": 50}
        async with httpx.AsyncClient(base_url=self.settings.rawg_base_url) as client:
            data = await self._request_with_retry(client, "GET", "/genres", params=params)

        await self.redis.set(cache_key, json.dumps(data), ex=META_TTL_SECONDS)
        return data

    async def list_platforms(self) -> dict[str, Any]:
        cache_key = "rawg:platforms"
        cached = await self.redis.get(cache_key)
        if cached:
            return json.loads(cached)

        api_key = self._require_api_key()
        params = {"key": api_key, "page_size": 50}
        async with httpx.AsyncClient(base_url=self.settings.rawg_base_url) as client:
            data = await self._request_with_retry(client, "GET", "/platforms", params=params)

        await self.redis.set(cache_key, json.dumps(data), ex=META_TTL_SECONDS)
        return data

    async def discover_section(
        self,
        *,
        cache_suffix: str,
        ordering: str,
        page_size: int = 12,
        dates: str | None = None,
    ) -> dict[str, Any]:
        cache_key = f"rawg:discover:{cache_suffix}:{ordering}:{dates or ''}:{page_size}"
        cached = await self.redis.get(cache_key)
        if cached:
            return json.loads(cached)

        data = await self.list_games(ordering=ordering, page=1, page_size=page_size, dates=dates)
        await self.redis.set(cache_key, json.dumps(data), ex=DISCOVER_TTL_SECONDS)
        return data
