"""Shared application exceptions."""

from __future__ import annotations


class ServiceError(Exception):
    """Base class for service-layer failures."""

    def __init__(self, detail: str, status_code: int = 500) -> None:
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


class ExternalServiceError(ServiceError):
    """Raised when an upstream dependency fails."""


class NotFoundError(ServiceError):
    """Raised when an entity cannot be resolved."""

    def __init__(self, detail: str = "Entity could not be resolved") -> None:
        super().__init__(detail=detail, status_code=404)
