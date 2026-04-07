"""Application settings and JSON-backed config loading."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from functools import lru_cache
from importlib.resources import files
from pathlib import Path
from typing import Any


ROOT_DIR = Path(__file__).resolve().parents[2]
CONFIG_DIR = ROOT_DIR / "config"
DEFAULT_STATE_DIR = Path.home() / ".cache" / "entity-category-api"


def _default_resource_dir() -> Path:
    """Return the installed package resource directory."""

    return Path(str(files("entity_category_api.resources")))


def _read_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


@dataclass(slots=True)
class Settings:
    """Runtime settings sourced from environment variables and config files."""

    host: str
    port: int
    log_level: str
    user_agent: str
    contact_email: str | None
    cache_path: Path
    unresolved_log_path: Path
    request_timeout_seconds: float
    retry_attempts: int
    wikidata_search_limit: int
    cache_ttl_seconds: int
    review_threshold: float
    high_confidence_threshold: float
    medium_confidence_threshold: float
    domain_mapping_path: Path
    resolver_config_path: Path


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Create and cache validated settings."""

    resource_dir = _default_resource_dir()
    resolver_config_path = resource_dir / "resolver_config.json"
    if not resolver_config_path.exists():
        resolver_config_path = CONFIG_DIR / "resolver_config.json"
    resolver_config = _read_json(resolver_config_path)

    cache_path = Path(
        os.getenv(
            "ENTITY_CATEGORY_API_CACHE_PATH",
            str(DEFAULT_STATE_DIR / "entity_category_api.sqlite3"),
        )
    )
    unresolved_log_path = Path(
        os.getenv(
            "ENTITY_CATEGORY_API_UNRESOLVED_LOG_PATH",
            str(DEFAULT_STATE_DIR / "unresolved_entities.jsonl"),
        )
    )

    return Settings(
        host=os.getenv("ENTITY_CATEGORY_API_HOST", "0.0.0.0"),
        port=int(os.getenv("ENTITY_CATEGORY_API_PORT", "8000")),
        log_level=os.getenv("ENTITY_CATEGORY_API_LOG_LEVEL", "INFO"),
        user_agent=os.getenv(
            "ENTITY_CATEGORY_API_USER_AGENT",
            "entity-category-api/0.1.0 (+https://github.com/shreyaskal3/company_classification)",
        ),
        contact_email=os.getenv("ENTITY_CATEGORY_API_CONTACT_EMAIL"),
        cache_path=cache_path,
        unresolved_log_path=unresolved_log_path,
        request_timeout_seconds=float(
            os.getenv("ENTITY_CATEGORY_API_REQUEST_TIMEOUT_SECONDS", "8.0")
        ),
        retry_attempts=int(os.getenv("ENTITY_CATEGORY_API_RETRY_ATTEMPTS", "2")),
        wikidata_search_limit=int(resolver_config["wikidata_search_limit"]),
        cache_ttl_seconds=int(resolver_config["cache_ttl_seconds"]),
        review_threshold=float(
            os.getenv(
                "ENTITY_CATEGORY_API_REVIEW_THRESHOLD",
                str(resolver_config["review_threshold"]),
            )
        ),
        high_confidence_threshold=float(
            os.getenv(
                "ENTITY_CATEGORY_API_HIGH_CONFIDENCE_THRESHOLD",
                str(resolver_config["high_confidence_threshold"]),
            )
        ),
        medium_confidence_threshold=float(
            resolver_config["medium_confidence_threshold"]
        ),
        domain_mapping_path=(
            resource_dir / "domain_mappings.json"
            if (resource_dir / "domain_mappings.json").exists()
            else CONFIG_DIR / "domain_mappings.json"
        ),
        resolver_config_path=resolver_config_path,
    )
