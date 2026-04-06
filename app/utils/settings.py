"""Application settings and JSON-backed config loading."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any


ROOT_DIR = Path(__file__).resolve().parents[2]
CONFIG_DIR = ROOT_DIR / "config"


def _read_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


@dataclass(slots=True)
class Settings:
    """Runtime settings sourced from environment variables and config files."""

    host: str
    port: int
    log_level: str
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

    resolver_config_path = CONFIG_DIR / "resolver_config.json"
    resolver_config = _read_json(resolver_config_path)

    cache_path = Path(
        os.getenv(
            "ENTITY_CATEGORY_API_CACHE_PATH",
            str(ROOT_DIR / ".cache" / "entity_category_api.sqlite3"),
        )
    )
    unresolved_log_path = Path(
        os.getenv(
            "ENTITY_CATEGORY_API_UNRESOLVED_LOG_PATH",
            str(ROOT_DIR / "unresolved_logs" / "unresolved_entities.jsonl"),
        )
    )

    return Settings(
        host=os.getenv("ENTITY_CATEGORY_API_HOST", "0.0.0.0"),
        port=int(os.getenv("ENTITY_CATEGORY_API_PORT", "8000")),
        log_level=os.getenv("ENTITY_CATEGORY_API_LOG_LEVEL", "INFO"),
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
        domain_mapping_path=CONFIG_DIR / "domain_mappings.json",
        resolver_config_path=resolver_config_path,
    )
