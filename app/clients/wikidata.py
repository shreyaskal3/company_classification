"""Wikidata client for search and entity data retrieval."""

from __future__ import annotations

from typing import Any

from app.clients.base import BaseHttpClient
from app.models.entities import ResolvedEntityData, SearchCandidate


class WikidataClient:
    """Client for Wikidata entity search and item fetch operations."""

    SEARCH_URL = "https://www.wikidata.org/w/api.php"
    ENTITY_URL_TEMPLATE = "https://www.wikidata.org/wiki/Special:EntityData/{entity_id}.json"

    def __init__(self, base_client: BaseHttpClient) -> None:
        self._base_client = base_client

    async def search_entities(self, query: str, limit: int) -> list[SearchCandidate]:
        """Search for candidate entities by label or alias."""

        payload = await self._base_client.get_json(
            url=self.SEARCH_URL,
            params={
                "action": "wbsearchentities",
                "format": "json",
                "language": "en",
                "type": "item",
                "search": query,
                "limit": limit,
            },
            cache_namespace="wikidata_search",
            cache_key_seed=f"wikidata-search:{query}:{limit}",
        )
        return [
            SearchCandidate(
                entity_id=item["id"],
                label=item.get("label", ""),
                description=item.get("description"),
                aliases=item.get("aliases", []),
                source="wikidata",
            )
            for item in payload.get("search", [])
        ]

    async def fetch_entity(self, entity_id: str) -> ResolvedEntityData | None:
        """Fetch and parse a Wikidata entity."""

        payload = await self._base_client.get_json(
            url=self.ENTITY_URL_TEMPLATE.format(entity_id=entity_id),
            params={},
            cache_namespace="wikidata_entity",
            cache_key_seed=f"wikidata-entity:{entity_id}",
        )
        entities = payload.get("entities", {})
        entity = entities.get(entity_id)
        if not entity:
            return None

        claims = entity.get("claims", {})
        linked_ids = self._collect_linked_entity_ids(claims)
        linked_labels = await self.fetch_entity_labels(sorted(linked_ids)) if linked_ids else {}

        label = entity.get("labels", {}).get("en", {}).get("value", entity_id)
        description = entity.get("descriptions", {}).get("en", {}).get("value")
        aliases = [item["value"] for item in entity.get("aliases", {}).get("en", [])]

        instance_of = self._extract_entity_labels(claims, "P31", linked_labels)
        industries = self._extract_entity_labels(claims, "P452", linked_labels)
        countries = self._extract_entity_labels(claims, "P17", linked_labels)
        if not countries:
            countries = self._extract_entity_labels(claims, "P495", linked_labels)
        parent_organization = next(
            iter(self._extract_entity_labels(claims, "P749", linked_labels)),
            None,
        )
        website = next(iter(self._extract_string_values(claims, "P856")), None)
        wikipedia_title = entity.get("sitelinks", {}).get("enwiki", {}).get("title")

        raw_source_fields = {
            "description": description,
            "aliases": aliases,
            "instance_of": instance_of,
            "industries": industries,
            "countries": countries,
            "official_website": website,
            "parent_organization": parent_organization,
            "linked_entity_labels": linked_labels,
        }

        return ResolvedEntityData(
            entity_id=entity_id,
            label=label,
            description=description,
            aliases=aliases,
            instance_of=instance_of,
            industries=industries,
            countries=countries,
            official_website=website,
            parent_organization=parent_organization,
            wikipedia_title=wikipedia_title,
            claims_used=self._claims_used(claims),
            raw_source_fields=raw_source_fields,
            resolution_method="wikidata_search_then_entity_fetch",
        )

    async def fetch_entity_labels(self, entity_ids: list[str]) -> dict[str, str]:
        """Resolve linked entity ids to English labels."""

        if not entity_ids:
            return {}

        payload = await self._base_client.get_json(
            url=self.SEARCH_URL,
            params={
                "action": "wbgetentities",
                "format": "json",
                "ids": "|".join(entity_ids),
                "languages": "en",
                "props": "labels",
            },
            cache_namespace="wikidata_labels",
            cache_key_seed=f"wikidata-labels:{'|'.join(entity_ids)}",
        )
        entities = payload.get("entities", {})
        return {
            entity_id: value.get("labels", {}).get("en", {}).get("value", entity_id)
            for entity_id, value in entities.items()
        }

    async def close(self) -> None:
        """Close the underlying HTTP client."""

        await self._base_client.close()

    @staticmethod
    def _claims_used(claims: dict[str, Any]) -> list[str]:
        relevant = ["P31", "P452", "P856", "P17", "P495", "P749"]
        return [claim for claim in relevant if claim in claims]

    @staticmethod
    def _collect_linked_entity_ids(claims: dict[str, Any]) -> set[str]:
        linked_ids: set[str] = set()
        for property_id in ("P31", "P452", "P17", "P495", "P749"):
            for claim in claims.get(property_id, []):
                value = (
                    claim.get("mainsnak", {})
                    .get("datavalue", {})
                    .get("value", {})
                    .get("id")
                )
                if value:
                    linked_ids.add(value)
        return linked_ids

    @staticmethod
    def _extract_entity_labels(
        claims: dict[str, Any],
        property_id: str,
        linked_labels: dict[str, str],
    ) -> list[str]:
        values: list[str] = []
        for claim in claims.get(property_id, []):
            entity_id = (
                claim.get("mainsnak", {})
                .get("datavalue", {})
                .get("value", {})
                .get("id")
            )
            if entity_id and entity_id in linked_labels and linked_labels[entity_id] not in values:
                values.append(linked_labels[entity_id])
        return values

    @staticmethod
    def _extract_string_values(claims: dict[str, Any], property_id: str) -> list[str]:
        values: list[str] = []
        for claim in claims.get(property_id, []):
            value = claim.get("mainsnak", {}).get("datavalue", {}).get("value")
            if isinstance(value, str) and value not in values:
                values.append(value)
        return values
