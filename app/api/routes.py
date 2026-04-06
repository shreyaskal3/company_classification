"""API route declarations."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.dependencies import get_resolver_service
from app.models.schemas import (
    BatchResolveRequest,
    BatchResolveResponse,
    DomainClassificationRequest,
    DomainClassificationResponse,
    HealthResponse,
    MappingsResponse,
    ResolveRequest,
    ResolveResult,
)
from app.services.resolver import EntityResolverService


router = APIRouter()


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    """Basic liveness endpoint."""

    return HealthResponse()


@router.post("/resolve", response_model=ResolveResult)
async def resolve_entity(
    request: ResolveRequest,
    resolver: EntityResolverService = Depends(get_resolver_service),
) -> ResolveResult:
    """Resolve a single entity request."""

    return await resolver.resolve(request)


@router.post("/batch-resolve", response_model=BatchResolveResponse)
async def batch_resolve(
    request: BatchResolveRequest,
    resolver: EntityResolverService = Depends(get_resolver_service),
) -> BatchResolveResponse:
    """Resolve many entities in a single request."""

    return await resolver.batch_resolve(request.items)


@router.get("/mappings", response_model=MappingsResponse)
async def get_mappings(
    resolver: EntityResolverService = Depends(get_resolver_service),
) -> MappingsResponse:
    """Return the current mapping configuration."""

    return resolver.get_mappings()


@router.post("/classify-domain", response_model=DomainClassificationResponse)
async def classify_domain(
    request: DomainClassificationRequest,
    resolver: EntityResolverService = Depends(get_resolver_service),
) -> DomainClassificationResponse:
    """Classify domains from provided source text or industry labels."""

    return resolver.classify_domain(request)
