"""Resolve merchant-like text values through the API."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import httpx


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Resolve merchant-like strings with entity-category-api.")
    parser.add_argument(
        "--api-url",
        default="http://localhost:8000/resolve",
        help="Resolver endpoint URL.",
    )
    parser.add_argument(
        "--csv",
        type=Path,
        default=None,
        help="Optional CSV file with a merchant_text column.",
    )
    parser.add_argument(
        "--entity",
        action="append",
        default=[],
        help="Inline merchant text value. Can be supplied multiple times.",
    )
    return parser.parse_args()


def iter_entities(args: argparse.Namespace) -> list[str]:
    entities = list(args.entity)
    if args.csv:
        with args.csv.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            entities.extend(row["merchant_text"] for row in reader if row.get("merchant_text"))
    return entities


def main() -> None:
    args = parse_args()
    entities = iter_entities(args)
    if not entities:
        raise SystemExit("Provide --entity values or a --csv file with a merchant_text column.")

    with httpx.Client(timeout=10.0) as client:
        for entity in entities:
            response = client.post(args.api_url, json={"entity_name": entity})
            response.raise_for_status()
            print(json.dumps(response.json(), ensure_ascii=False))


if __name__ == "__main__":
    main()
