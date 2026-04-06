"""Reusable HTTP client wrapper with timeout, retries, and optional caching."""

from __future__ import annotations

import asyncio
import json
from hashlib import sha256
from typing import Any

import httpx

from app.services.cache import SQLiteCache
from app.utils.errors import ExternalServiceError
from app.utils.logging import get_logger


LOGGER = get_logger(__name__)


class BaseHttpClient:
    """Thin async HTTP client with consistent retries and cache integration."""

    def __init__(
        self,
        *,
        cache: SQLiteCache,
        timeout_seconds: float,
        retry_attempts: int,
        cache_ttl_seconds: int,
        headers: dict[str, str] | None = None,
    ) -> None:
        self._cache = cache
        self._timeout = timeout_seconds
        self._retry_attempts = retry_attempts
        self._cache_ttl_seconds = cache_ttl_seconds
        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(timeout_seconds),
            headers=headers or {"User-Agent": "entity-category-api/0.1.0"},
        )

    async def get_json(
        self,
        *,
        url: str,
        params: dict[str, Any],
        cache_namespace: str,
        cache_key_seed: str,
        use_cache: bool = True,
    ) -> dict[str, Any]:
        """Return JSON from a GET request with retries and cache."""

        cache_key = sha256(cache_key_seed.encode("utf-8")).hexdigest()
        if use_cache:
            cached = self._cache.get_json(cache_namespace, cache_key)
            if cached is not None:
                return cached

        last_error: Exception | None = None
        for attempt in range(self._retry_attempts + 1):
            try:
                response = await self._client.get(url, params=params)
                response.raise_for_status()
                payload = response.json()
                if use_cache:
                    self._cache.set_json(
                        cache_namespace,
                        cache_key,
                        payload,
                        ttl_seconds=self._cache_ttl_seconds,
                    )
                return payload
            except (httpx.HTTPError, ValueError) as exc:
                last_error = exc
                if attempt >= self._retry_attempts:
                    break
                await asyncio.sleep(0.25 * (attempt + 1))

        LOGGER.warning("Upstream request failed", extra={"url": url, "params": params})
        raise ExternalServiceError(
            f"Failed to retrieve upstream data from {url}: {last_error}",
            status_code=503,
        ) from last_error

    async def get_text(
        self,
        *,
        url: str,
        params: dict[str, Any] | None,
        cache_namespace: str,
        cache_key_seed: str,
        use_cache: bool = True,
    ) -> str:
        """Return text from a GET request with retries and cache."""

        cache_key = sha256(cache_key_seed.encode("utf-8")).hexdigest()
        if use_cache:
            cached = self._cache.get_json(cache_namespace, cache_key)
            if cached is not None:
                return str(cached.get("text", ""))

        last_error: Exception | None = None
        for attempt in range(self._retry_attempts + 1):
            try:
                response = await self._client.get(url, params=params)
                response.raise_for_status()
                payload = response.text
                if use_cache:
                    self._cache.set_json(
                        cache_namespace,
                        cache_key,
                        {"text": payload},
                        ttl_seconds=self._cache_ttl_seconds,
                    )
                return payload
            except (httpx.HTTPError, json.JSONDecodeError, ValueError) as exc:
                last_error = exc
                if attempt >= self._retry_attempts:
                    break
                await asyncio.sleep(0.25 * (attempt + 1))

        LOGGER.warning("Upstream request failed", extra={"url": url, "params": params})
        raise ExternalServiceError(
            f"Failed to retrieve upstream data from {url}: {last_error}",
            status_code=503,
        ) from last_error

    async def close(self) -> None:
        """Close the underlying HTTP client."""

        await self._client.aclose()
