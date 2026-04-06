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

    wikidata_http = BaseHttpClient(
        cache=cache,
        timeout_seconds=resolved_settings.request_timeout_seconds,
        retry_attempts=resolved_settings.retry_attempts,
        cache_ttl_seconds=resolved_settings.cache_ttl_seconds,
    )
    wikipedia_http = BaseHttpClient(
        cache=cache,
        timeout_seconds=resolved_settings.request_timeout_seconds,
        retry_attempts=resolved_settings.retry_attempts,
        cache_ttl_seconds=resolved_settings.cache_ttl_seconds,
    )
    website_http = BaseHttpClient(
        cache=cache,
        timeout_seconds=resolved_settings.request_timeout_seconds,
        retry_attempts=resolved_settings.retry_attempts,
        cache_ttl_seconds=resolved_settings.cache_ttl_seconds,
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
