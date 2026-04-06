"""Website metadata enrichment client used for explicit website hints."""

from __future__ import annotations

import re
from html import unescape
from urllib.parse import urlparse

from app.clients.base import BaseHttpClient


class WebsiteMetadataClient:
    """Fetch lightweight metadata from a public website."""

    def __init__(self, base_client: BaseHttpClient) -> None:
        self._base_client = base_client

    async def fetch_metadata(self, website_hint: str) -> dict[str, str | None]:
        """Fetch title and meta description from a website hint."""

        url = self._normalize_url(website_hint)
        html = await self._base_client.get_text(
            url=url,
            params=None,
            cache_namespace="website_metadata",
            cache_key_seed=f"website-metadata:{url}",
        )
        title = self._extract_first(r"<title[^>]*>(.*?)</title>", html)
        description = self._extract_first(
            r'<meta[^>]+name=["\']description["\'][^>]+content=["\'](.*?)["\']',
            html,
        ) or self._extract_first(
            r'<meta[^>]+property=["\']og:description["\'][^>]+content=["\'](.*?)["\']',
            html,
        )
        canonical_url = self._extract_first(
            r'<link[^>]+rel=["\']canonical["\'][^>]+href=["\'](.*?)["\']',
            html,
        )
        return {
            "url": canonical_url or url,
            "title": title,
            "description": description,
        }

    async def close(self) -> None:
        """Close the underlying HTTP client."""

        await self._base_client.close()

    @staticmethod
    def _normalize_url(website_hint: str) -> str:
        url = website_hint.strip()
        if not url.startswith(("http://", "https://")):
            url = f"https://{url}"
        parsed = urlparse(url)
        return parsed.geturl()

    @staticmethod
    def _extract_first(pattern: str, text: str) -> str | None:
        match = re.search(pattern, text, flags=re.IGNORECASE | re.DOTALL)
        if not match:
            return None
        value = re.sub(r"\s+", " ", unescape(match.group(1))).strip()
        return value or None
