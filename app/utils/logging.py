"""Logging helpers for the application."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any


def configure_logging(level: str) -> None:
    """Configure process-wide logging once."""

    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


def get_logger(name: str) -> logging.Logger:
    """Return a module logger."""

    return logging.getLogger(name)


def append_jsonl(path: Path, payload: dict[str, Any]) -> None:
    """Append a JSON record to a file, creating parent directories as needed."""

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=True) + "\n")
