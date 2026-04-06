"""Wikipedia fallback client for search and page summary enrichment."""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from app.clients.base import BaseHttpClient


class WikipediaClient:
    """Client for Wikipedia page search and summary lookup."""

    API_URL = "https://en.wikipedia.org/w/api.php"
    SUMMARY_URL_TEMPLATE = "https://en.wikipedia.org/api/rest_v1/page/summary/{title}"

    def __init__(self, base_client: BaseHttpClient) -> None:
        self._base_client = base_client

    async def search_pages(self, query: str, limit: int = 5) -> list[dict[str, Any]]:
        """Search Wikipedia pages using the MediaWiki search endpoint."""

        payload = await self._base_client.get_json(
            url=self.API_URL,
            params={
                "action": "query",
                "format": "json",
                "list": "search",
                "srsearch": query,
                "srlimit": limit,
            },
            cache_namespace="wikipedia_search",
            cache_key_seed=f"wikipedia-search:{query}:{limit}",
        )
        return payload.get("query", {}).get("search", [])

    async def fetch_summary(self, title: str) -> dict[str, Any]:
        """Fetch a page summary by title."""

        encoded_title = quote(title.replace(" ", "_"), safe="_")
        return await self._base_client.get_json(
            url=self.SUMMARY_URL_TEMPLATE.format(title=encoded_title),
            params={},
            cache_namespace="wikipedia_summary",
            cache_key_seed=f"wikipedia-summary:{title}",
        )

    async def fetch_pageprops(self, title: str) -> dict[str, Any]:
        """Fetch page properties such as wikibase_item."""

        payload = await self._base_client.get_json(
            url=self.API_URL,
            params={
                "action": "query",
                "format": "json",
                "prop": "pageprops",
                "titles": title,
            },
            cache_namespace="wikipedia_pageprops",
            cache_key_seed=f"wikipedia-pageprops:{title}",
        )
        pages = payload.get("query", {}).get("pages", {})
        return next(iter(pages.values()), {})

    async def close(self) -> None:
        """Close the underlying HTTP client."""

        await self._base_client.close()
