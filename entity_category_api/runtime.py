"""Programmatic runtime interface for using the resolver as a Python package."""

from __future__ import annotations

import asyncio

from app.api.dependencies import build_resolver_service
from app.models.schemas import (
    BatchResolveResponse,
    DomainClassificationRequest,
    DomainClassificationResponse,
    ResolveRequest,
    ResolveResult,
)
from app.services.resolver import EntityResolverService
from app.utils.settings import Settings


class EntityCategoryResolver:
    """High-level programmatic interface around the service-layer resolver."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._service = build_resolver_service(settings)

    async def resolve(
        self,
        entity_name: str,
        *,
        country_hint: str | None = None,
        website_hint: str | None = None,
    ) -> ResolveResult:
        """Resolve a single entity asynchronously."""

        return await self._service.resolve(
            ResolveRequest(
                entity_name=entity_name,
                country_hint=country_hint,
                website_hint=website_hint,
            )
        )

    async def batch_resolve(
        self,
        items: list[ResolveRequest],
    ) -> BatchResolveResponse:
        """Resolve multiple entities asynchronously."""

        return await self._service.batch_resolve(items)

    def classify_domain(
        self,
        request: DomainClassificationRequest,
    ) -> DomainClassificationResponse:
        """Run direct domain classification without a network lookup."""

        return self._service.classify_domain(request)

    async def aclose(self) -> None:
        """Close network clients and cache handles."""

        await self._service.close()


def create_resolver(settings: Settings | None = None) -> EntityCategoryResolver:
    """Create a package-facing resolver instance."""

    return EntityCategoryResolver(settings=settings)


def resolve_entity(
    entity_name: str,
    *,
    country_hint: str | None = None,
    website_hint: str | None = None,
    settings: Settings | None = None,
) -> ResolveResult:
    """Resolve one entity in a one-shot synchronous call."""

    async def _runner() -> ResolveResult:
        resolver = create_resolver(settings=settings)
        try:
            return await resolver.resolve(
                entity_name,
                country_hint=country_hint,
                website_hint=website_hint,
            )
        finally:
            await resolver.aclose()

    return asyncio.run(_runner())


def batch_resolve_entities(
    items: list[ResolveRequest],
    *,
    settings: Settings | None = None,
) -> BatchResolveResponse:
    """Resolve many entities in a one-shot synchronous call."""

    async def _runner() -> BatchResolveResponse:
        resolver = create_resolver(settings=settings)
        try:
            return await resolver.batch_resolve(items)
        finally:
            await resolver.aclose()

    return asyncio.run(_runner())
