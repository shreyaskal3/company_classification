"""Tests for the public installable package interface."""

from __future__ import annotations

import subprocess
import sys
import asyncio
from importlib.resources import files

from entity_category_api import (
    DomainClassificationRequest,
    __version__,
    create_app,
    create_resolver,
)
from entity_category_api.resources import __name__ as resources_package


def test_public_package_exports(test_settings) -> None:
    app = create_app(test_settings)
    resolver = create_resolver(test_settings)
    try:
        response = resolver.classify_domain(
            DomainClassificationRequest(
                industries=["software company"],
                description="AI platform for enterprise workflows.",
            )
        )
    finally:
        asyncio.run(resolver.aclose())

    assert app.title == "entity-category-api"
    assert __version__ == "0.1.0"
    assert "software" in response.business_domain


def test_packaged_resources_exist() -> None:
    resource_dir = files(resources_package)
    assert (resource_dir / "domain_mappings.json").is_file()
    assert (resource_dir / "resolver_config.json").is_file()


def test_python_module_cli_help() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "entity_category_api", "--help"],
        check=True,
        capture_output=True,
        text=True,
    )
    assert "Resolve companies/entities" in result.stdout
