"""Console entrypoints for the installed package."""

from __future__ import annotations

import argparse
import json

import uvicorn

from app.main import create_app
from app.models.schemas import ResolveRequest
from app.utils.settings import get_settings
from entity_category_api.runtime import batch_resolve_entities, resolve_entity


def run_server() -> None:
    """Run the packaged ASGI server."""

    settings = get_settings()
    parser = argparse.ArgumentParser(description="Run the entity-category-api ASGI server.")
    parser.add_argument("--host", default=settings.host, help="Bind host.")
    parser.add_argument("--port", type=int, default=settings.port, help="Bind port.")
    parser.add_argument(
        "--log-level",
        default=settings.log_level.lower(),
        help="Uvicorn log level.",
    )
    args = parser.parse_args()
    uvicorn.run(
        create_app(),
        host=args.host,
        port=args.port,
        log_level=args.log_level.lower(),
    )


def run_resolve() -> None:
    """Resolve entities from the command line."""

    parser = argparse.ArgumentParser(description="Resolve companies/entities using entity-category-api.")
    parser.add_argument("entity_name", nargs="?", help="Entity name to resolve.")
    parser.add_argument("--country-hint", default=None, help="Country hint such as IN or India.")
    parser.add_argument("--website-hint", default=None, help="Website hint such as arya.ai.")
    parser.add_argument(
        "--batch-file",
        default=None,
        help="Optional JSON file containing a list of ResolveRequest objects.",
    )
    args = parser.parse_args()

    if args.batch_file:
        with open(args.batch_file, "r", encoding="utf-8") as handle:
            payload = json.load(handle)
        items = [ResolveRequest.model_validate(item) for item in payload]
        result = batch_resolve_entities(items)
        print(json.dumps(result.model_dump(), indent=2))
        return

    if not args.entity_name:
        parser.error("Either provide entity_name or use --batch-file.")

    result = resolve_entity(
        args.entity_name,
        country_hint=args.country_hint,
        website_hint=args.website_hint,
    )
    print(json.dumps(result.model_dump(), indent=2))
