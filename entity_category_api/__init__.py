"""Public package interface for entity-category-api."""

from entity_category_api.runtime import (
    EntityCategoryResolver,
    batch_resolve_entities,
    create_resolver,
    resolve_entity,
)
from app.main import create_app
from app.models.schemas import (
    BatchResolveRequest,
    BatchResolveResponse,
    DomainClassificationRequest,
    DomainClassificationResponse,
    ResolveRequest,
    ResolveResult,
)

__all__ = [
    "BatchResolveRequest",
    "BatchResolveResponse",
    "DomainClassificationRequest",
    "DomainClassificationResponse",
    "EntityCategoryResolver",
    "ResolveRequest",
    "ResolveResult",
    "batch_resolve_entities",
    "create_app",
    "create_resolver",
    "resolve_entity",
]

__version__ = "0.1.0"
