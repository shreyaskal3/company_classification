"""Dependency construction for API handlers."""

from __future__ import annotations

from app.clients.base import BaseHttpClient
from app.clients.wikidata import WikidataClient
from app.clients.website import WebsiteMetadataClient
from app.clients.wikipedia import WikipediaClient
from app.mappers.domain_mapper import DomainMapper
from app.services.cache import SQLiteCache
from app.services.resolver import EntityResolverService
from app.utils.settings import Settings, get_settings


def build_resolver_service(settings: Settings | None = None) -> EntityResolverService:
    """Construct the application service graph."""

    resolved_settings = settings or get_settings()
    cache = SQLiteCache(resolved_settings.cache_path)
    base_headers = {
        "User-Agent": resolved_settings.user_agent,
        "Accept": "application/json, text/plain;q=0.9, */*;q=0.8",
        "Accept-Language": "en",
    }
    if resolved_settings.contact_email:
        base_headers["From"] = resolved_settings.contact_email

    wikidata_http = BaseHttpClient(
        cache=cache,
        timeout_seconds=resolved_settings.request_timeout_seconds,
        retry_attempts=resolved_settings.retry_attempts,
        cache_ttl_seconds=resolved_settings.cache_ttl_seconds,
        headers=base_headers,
    )
    wikipedia_http = BaseHttpClient(
        cache=cache,
        timeout_seconds=resolved_settings.request_timeout_seconds,
        retry_attempts=resolved_settings.retry_attempts,
        cache_ttl_seconds=resolved_settings.cache_ttl_seconds,
        headers=base_headers,
    )
    website_http = BaseHttpClient(
        cache=cache,
        timeout_seconds=resolved_settings.request_timeout_seconds,
        retry_attempts=resolved_settings.retry_attempts,
        cache_ttl_seconds=resolved_settings.cache_ttl_seconds,
        headers=base_headers,
    )

    return EntityResolverService(
        settings=resolved_settings,
        cache=cache,
        wikidata_client=WikidataClient(wikidata_http),
        wikipedia_client=WikipediaClient(wikipedia_http),
        website_client=WebsiteMetadataClient(website_http),
        domain_mapper=DomainMapper(resolved_settings.domain_mapping_path),
    )


def get_resolver_service() -> EntityResolverService:
    """Fetch the singleton resolver service from the FastAPI application state."""

    service = getattr(get_resolver_service, "_service", None)
    if service is None:
        service = build_resolver_service()
        setattr(get_resolver_service, "_service", service)
    return service
