"""FastAPI application entrypoint."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.dependencies import build_resolver_service, get_resolver_service
from app.api.routes import router
from app.models.schemas import ErrorResponse
from app.utils.errors import ServiceError
from app.utils.logging import configure_logging
from app.utils.settings import Settings, get_settings


def create_app(settings: Settings | None = None) -> FastAPI:
    """Application factory used by production and tests."""

    resolved_settings = settings or get_settings()
    configure_logging(resolved_settings.log_level)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        service = build_resolver_service(resolved_settings)
        setattr(get_resolver_service, "_service", service)
        try:
            yield
        finally:
            await service.close()
            setattr(get_resolver_service, "_service", None)

    app = FastAPI(
        title="entity-category-api",
        version="0.1.0",
        description="Resolve companies and organizations into normalized categories using Wikidata and Wikipedia.",
        lifespan=lifespan,
    )
    app.include_router(router)

    @app.exception_handler(ServiceError)
    async def handle_service_error(_: Request, exc: ServiceError) -> JSONResponse:
        payload = ErrorResponse(error=exc.__class__.__name__, detail=exc.detail)
        return JSONResponse(status_code=exc.status_code, content=payload.model_dump())

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        _: Request, exc: RequestValidationError
    ) -> JSONResponse:
        payload = ErrorResponse(error="ValidationError", detail=exc.errors())
        return JSONResponse(status_code=422, content=payload.model_dump())

    return app


app = create_app()
