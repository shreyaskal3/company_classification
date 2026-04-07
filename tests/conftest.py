"""Shared test fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.mappers.domain_mapper import DomainMapper
from app.models.entities import ResolvedEntityData, SearchCandidate
from app.services.cache import SQLiteCache
from app.services.resolver import EntityResolverService
from app.utils.settings import Settings


ROOT_DIR = Path(__file__).resolve().parents[1]


class FakeWikidataClient:
    """Deterministic fake for resolver tests."""

    def __init__(self) -> None:
        self._search_index = {
            "canva": [
                SearchCandidate(entity_id="QCANVA", label="Canva"),
            ],
            "aviva": [
                SearchCandidate(entity_id="QAVIVA", label="Aviva"),
            ],
            "aviva life": [
                SearchCandidate(entity_id="QAVIVA", label="Aviva"),
            ],
            "funding circle": [
                SearchCandidate(entity_id="QFUNDING", label="Funding Circle"),
            ],
            "iwoca": [
                SearchCandidate(entity_id="QIWOCA", label="Iwoca"),
            ],
            "apple": [
                SearchCandidate(entity_id="QAPPLE_INC", label="Apple"),
                SearchCandidate(entity_id="QAPPLE_CORPS", label="Apple Corps"),
            ],
            "arya ai": [
                SearchCandidate(entity_id="QARYA_AIKOT", label="Arya Aikot"),
            ],
            "unknown merchant": [],
            "made up entity": [],
        }
        self._entities = {
            "QCANVA": ResolvedEntityData(
                entity_id="QCANVA",
                label="Canva",
                description="Australian software company offering a graphic design platform.",
                aliases=["Canva Pty Ltd"],
                instance_of=["software company"],
                industries=["software company", "graphic design"],
                countries=["Australia"],
                official_website="https://www.canva.com",
                parent_organization=None,
                wikipedia_title="Canva",
                claims_used=["P31", "P452", "P856", "P17"],
                raw_source_fields={},
                resolution_method="wikidata_search_then_entity_fetch",
            ),
            "QAVIVA": ResolvedEntityData(
                entity_id="QAVIVA",
                label="Aviva",
                description="British multinational insurance company headquartered in London.",
                aliases=["Aviva plc", "Aviva Life"],
                instance_of=["insurance company"],
                industries=["insurance company", "financial services"],
                countries=["United Kingdom"],
                official_website="https://www.aviva.com",
                parent_organization=None,
                wikipedia_title="Aviva",
                claims_used=["P31", "P452", "P856", "P17"],
                raw_source_fields={},
                resolution_method="wikidata_search_then_entity_fetch",
            ),
            "QFUNDING": ResolvedEntityData(
                entity_id="QFUNDING",
                label="Funding Circle",
                description="British financial technology company focused on peer-to-peer lending for businesses.",
                aliases=["Funding Circle Holdings"],
                instance_of=["financial technology company"],
                industries=["peer-to-peer lending company", "financial technology"],
                countries=["United Kingdom"],
                official_website="https://www.fundingcircle.com",
                parent_organization=None,
                wikipedia_title="Funding Circle",
                claims_used=["P31", "P452", "P856", "P17"],
                raw_source_fields={},
                resolution_method="wikidata_search_then_entity_fetch",
            ),
            "QIWOCA": ResolvedEntityData(
                entity_id="QIWOCA",
                label="Iwoca",
                description="Fintech lender providing credit facilities to small businesses.",
                aliases=["iwoca"],
                instance_of=["financial technology company"],
                industries=["lending", "financial technology"],
                countries=["United Kingdom"],
                official_website="https://www.iwoca.co.uk",
                parent_organization=None,
                wikipedia_title="Iwoca",
                claims_used=["P31", "P452", "P856", "P17"],
                raw_source_fields={},
                resolution_method="wikidata_search_then_entity_fetch",
            ),
            "QAPPLE_INC": ResolvedEntityData(
                entity_id="QAPPLE_INC",
                label="Apple",
                description="American technology company that designs consumer electronics and software.",
                aliases=["Apple Inc."],
                instance_of=["technology company"],
                industries=["software company", "consumer electronics"],
                countries=["United States"],
                official_website="https://www.apple.com",
                parent_organization=None,
                wikipedia_title="Apple Inc.",
                claims_used=["P31", "P452", "P856", "P17"],
                raw_source_fields={},
                resolution_method="wikidata_search_then_entity_fetch",
            ),
            "QAPPLE_CORPS": ResolvedEntityData(
                entity_id="QAPPLE_CORPS",
                label="Apple Corps",
                description="British multimedia corporation founded by the Beatles.",
                aliases=["Apple Records"],
                instance_of=["media company"],
                industries=["record label"],
                countries=["United Kingdom"],
                official_website="https://www.applecorps.com",
                parent_organization=None,
                wikipedia_title="Apple Corps",
                claims_used=["P31", "P452", "P856", "P17"],
                raw_source_fields={},
                resolution_method="wikidata_search_then_entity_fetch",
            ),
            "QARYA_AIKOT": ResolvedEntityData(
                entity_id="QARYA_AIKOT",
                label="Arya Aikot",
                description="Researcher.",
                aliases=[],
                instance_of=["human"],
                industries=[],
                countries=[],
                official_website=None,
                parent_organization=None,
                wikipedia_title=None,
                claims_used=["P31"],
                raw_source_fields={},
                resolution_method="wikidata_search_then_entity_fetch",
            ),
        }

    async def search_entities(self, query: str, limit: int) -> list[SearchCandidate]:
        return self._search_index.get(query, [])[:limit]

    async def fetch_entity(self, entity_id: str) -> ResolvedEntityData | None:
        return self._entities.get(entity_id)

    async def close(self) -> None:
        return None


class FakeWikipediaClient:
    """Deterministic fake for fallback tests."""

    def __init__(self) -> None:
        self._search_index = {
            "unknown merchant": [
                {"title": "Unknown Merchant", "snippet": "A small local retailer."},
            ],
            "made up entity": [
                {"title": "Made Up Entity", "snippet": "An unclear organization with sparse public information."},
            ],
            "arya ai": [
                {"title": "Chandra Arya", "snippet": "Indian-Canadian politician and former member of Parliament."},
            ],
        }
        self._summaries = {
            "Unknown Merchant": {
                "title": "Unknown Merchant",
                "extract": "Unknown Merchant is described as a local retailer serving neighborhood customers.",
            },
            "Made Up Entity": {
                "title": "Made Up Entity",
                "extract": "Made Up Entity is an organization referenced in a few public sources without clear industry details.",
            },
            "Chandra Arya": {
                "title": "Chandra Arya",
                "extract": "Chandra Arya is an Indian-Canadian politician who served as a member of Parliament.",
            },
        }
        self._pageprops = {
            "Unknown Merchant": {"pageprops": {}},
            "Made Up Entity": {"pageprops": {}},
            "Chandra Arya": {"pageprops": {}},
        }

    async def search_pages(self, query: str, limit: int = 5) -> list[dict[str, str]]:
        return self._search_index.get(query, [])[:limit]

    async def fetch_summary(self, title: str) -> dict[str, str]:
        return self._summaries[title]

    async def fetch_pageprops(self, title: str) -> dict[str, dict[str, str]]:
        return self._pageprops[title]

    async def close(self) -> None:
        return None


class FakeWebsiteMetadataClient:
    """Deterministic fake for website metadata enrichment."""

    async def fetch_metadata(self, website_hint: str) -> dict[str, str | None]:
        normalized = website_hint.replace("https://", "").replace("http://", "")
        if normalized == "arya.ai":
            return {
                "url": "https://arya.ai",
                "title": "Arya.ai: Enterprise-Grade AI Solutions",
                "description": "Accelerate AI adoption with Arya.ai’s production-ready solutions for financial institutions and enterprises.",
            }
        return {"url": website_hint, "title": None, "description": None}

    async def close(self) -> None:
        return None


@pytest.fixture
def test_settings(tmp_path: Path) -> Settings:
    return Settings(
        host="127.0.0.1",
        port=8000,
        log_level="INFO",
        user_agent="entity-category-api-test/0.1.0",
        contact_email=None,
        cache_path=tmp_path / "cache.sqlite3",
        unresolved_log_path=tmp_path / "unresolved.jsonl",
        request_timeout_seconds=1.0,
        retry_attempts=0,
        wikidata_search_limit=5,
        cache_ttl_seconds=3600,
        review_threshold=0.65,
        high_confidence_threshold=0.85,
        medium_confidence_threshold=0.5,
        domain_mapping_path=ROOT_DIR / "config" / "domain_mappings.json",
        resolver_config_path=ROOT_DIR / "config" / "resolver_config.json",
    )


@pytest.fixture
def resolver_service(test_settings: Settings) -> EntityResolverService:
    cache = SQLiteCache(test_settings.cache_path)
    mapper = DomainMapper(test_settings.domain_mapping_path)
    return EntityResolverService(
        settings=test_settings,
        cache=cache,
        wikidata_client=FakeWikidataClient(),
        wikipedia_client=FakeWikipediaClient(),
        website_client=FakeWebsiteMetadataClient(),
        domain_mapper=mapper,
    )
