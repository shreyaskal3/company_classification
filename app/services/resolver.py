"""Core resolution pipeline."""

from __future__ import annotations

import asyncio
import re
from hashlib import sha256
from typing import Any
from urllib.parse import urlparse

from rapidfuzz import fuzz

from app.clients.wikidata import WikidataClient
from app.clients.website import WebsiteMetadataClient
from app.clients.wikipedia import WikipediaClient
from app.mappers.domain_mapper import DomainMapper
from app.models.entities import CandidateEvaluation, ResolvedEntityData, SearchCandidate
from app.models.schemas import (
    BatchResolveResponse,
    DomainClassificationRequest,
    DomainClassificationResponse,
    MappingsResponse,
    RawSourceFields,
    ResolveRequest,
    ResolveResult,
)
from app.services.cache import SQLiteCache
from app.services.normalizer import normalize_entity_name
from app.utils.errors import ExternalServiceError
from app.utils.logging import append_jsonl, get_logger
from app.utils.settings import Settings


LOGGER = get_logger(__name__)
_CACHE_VERSION = "v2"
_PERSON_LIKE_TERMS = {
    "politician",
    "actor",
    "actress",
    "researcher",
    "singer",
    "footballer",
    "cricketer",
    "member of parliament",
    "mp",
    "born ",
    "born)",
}
_COUNTRY_SYNONYMS = {
    "GB": ["united kingdom", "great britain", "britain", "uk", "england"],
    "UK": ["united kingdom", "great britain", "britain", "uk", "england"],
    "US": ["united states", "usa", "united states of america", "america"],
    "USA": ["united states", "usa", "united states of america", "america"],
    "IN": ["india", "republic of india"],
    "IND": ["india", "republic of india"],
}


class EntityResolverService:
    """Service implementing the entity resolution and categorization workflow."""

    def __init__(
        self,
        *,
        settings: Settings,
        cache: SQLiteCache,
        wikidata_client: WikidataClient,
        wikipedia_client: WikipediaClient,
        website_client: WebsiteMetadataClient,
        domain_mapper: DomainMapper,
    ) -> None:
        self._settings = settings
        self._cache = cache
        self._wikidata = wikidata_client
        self._wikipedia = wikipedia_client
        self._website = website_client
        self._domain_mapper = domain_mapper

    async def resolve(self, request: ResolveRequest) -> ResolveResult:
        """Resolve a single entity request."""

        normalized = normalize_entity_name(request.entity_name)
        cached = self._cache_lookup_result(request, normalized.cleaned)
        if cached is not None:
            return ResolveResult.model_validate(cached)

        wikidata_result = await self._resolve_from_wikidata(request, normalized.match_text)
        if wikidata_result and wikidata_result.confidence_score >= self._settings.review_threshold:
            self._cache_result(request, wikidata_result)
            return wikidata_result

        fallback_result = await self._resolve_from_wikipedia(request, normalized.match_text)
        website_result = await self._resolve_from_website_hint(request)
        final_result = self._pick_best_result(
            request=request,
            normalized_name=normalized.cleaned,
            wikidata_result=wikidata_result,
            fallback_result=fallback_result,
            website_result=website_result,
        )
        if final_result.review_required:
            self._log_unresolved(request, final_result)
        self._cache_result(request, final_result)
        return final_result

    async def batch_resolve(self, requests: list[ResolveRequest]) -> BatchResolveResponse:
        """Resolve many entities concurrently."""

        results = await asyncio.gather(*(self.resolve(item) for item in requests))
        return BatchResolveResponse(results=results)

    def classify_domain(
        self, request: DomainClassificationRequest
    ) -> DomainClassificationResponse:
        """Apply the domain mapper without performing entity resolution."""

        return self._domain_mapper.classify(
            industries=request.industries,
            description=request.description,
            summary=request.summary,
        )

    def get_mappings(self) -> MappingsResponse:
        """Expose the active mapping configuration."""

        return self._domain_mapper.mappings_response()

    async def close(self) -> None:
        """Close external clients and cache resources."""

        await self._wikidata.close()
        await self._wikipedia.close()
        await self._website.close()
        self._cache.close()

    async def _resolve_from_wikidata(
        self, request: ResolveRequest, match_text: str
    ) -> ResolveResult | None:
        candidates = await self._wikidata.search_entities(
            query=match_text,
            limit=self._settings.wikidata_search_limit,
        )
        if not candidates:
            return None

        evaluations = await self._evaluate_candidates(request, match_text, candidates)
        if not evaluations:
            return None

        best = max(evaluations, key=lambda item: item.score)
        classification = self._domain_mapper.classify(
            industries=best.entity.industries,
            description=best.entity.description,
            instance_of=best.entity.instance_of,
        )
        result = ResolveResult(
            input_entity_name=request.entity_name,
            normalized_entity_name=best.entity.label,
            wikidata_id=best.entity.entity_id,
            wikipedia_title=best.entity.wikipedia_title,
            industry=best.entity.industries,
            business_domain=classification.business_domain,
            country=next(iter(best.entity.countries), None),
            official_website=best.entity.official_website,
            confidence_score=round(best.score, 4),
            confidence_band=best.band,
            resolution_method=best.entity.resolution_method,
            raw_source_fields=RawSourceFields(
                description=best.entity.description,
                claims_used=best.entity.claims_used,
                aliases=best.entity.aliases,
                instance_of=best.entity.instance_of,
                countries=best.entity.countries,
                parent_organization=best.entity.parent_organization,
                score_components=best.components,
                source="wikidata",
            ),
            review_required=best.score < self._settings.review_threshold,
        )
        return result

    async def _resolve_from_wikipedia(
        self, request: ResolveRequest, match_text: str
    ) -> ResolveResult | None:
        pages = await self._wikipedia.search_pages(match_text, limit=5)
        if not pages:
            return None

        ranked_pages = sorted(
            pages,
            key=lambda page: fuzz.token_set_ratio(match_text, page.get("title", "").lower()),
            reverse=True,
        )
        for page in ranked_pages:
            title = page.get("title")
            if not title:
                continue

            summary_payload = await self._wikipedia.fetch_summary(title)
            pageprops = await self._wikipedia.fetch_pageprops(title)
            summary = summary_payload.get("extract")
            title_score = fuzz.token_set_ratio(match_text, title.lower()) / 100
            if self._should_reject_wikipedia_page(
                request=request,
                title=title,
                snippet=page.get("snippet", ""),
                summary=summary,
                title_score=title_score,
            ):
                continue

            classification = self._domain_mapper.classify(
                industries=[],
                description=summary,
                summary=summary,
            )
            summary_bonus = 0.1 if summary else 0.0
            score = min(
                self._settings.review_threshold - 0.01,
                round(title_score * 0.5 + summary_bonus + 0.05, 4),
            )

            return ResolveResult(
                input_entity_name=request.entity_name,
                normalized_entity_name=title,
                wikidata_id=pageprops.get("pageprops", {}).get("wikibase_item"),
                wikipedia_title=title,
                industry=[],
                business_domain=classification.business_domain,
                country=None,
                official_website=None,
                confidence_score=score,
                confidence_band=self._confidence_band(score),
                resolution_method="wikipedia_search_fallback",
                raw_source_fields=RawSourceFields(
                    description=page.get("snippet"),
                    claims_used=[],
                    summary=summary,
                    score_components={
                        "title_match": round(title_score, 4),
                        "summary_bonus": summary_bonus,
                    },
                    source="wikipedia",
                ),
                review_required=score < self._settings.review_threshold,
            )
        return None

    async def _resolve_from_website_hint(
        self, request: ResolveRequest
    ) -> ResolveResult | None:
        if not request.website_hint:
            return None

        try:
            metadata = await self._website.fetch_metadata(request.website_hint)
        except ExternalServiceError:
            return None
        title = metadata.get("title")
        description = metadata.get("description")
        official_url = metadata.get("url") or request.website_hint
        if not title and not description:
            return None

        normalized_name = self._website_brand_name(title, official_url)
        classification = self._domain_mapper.classify(
            industries=[],
            description=description,
            summary=" ".join(filter(None, [title, description])),
        )
        score = min(
            self._settings.review_threshold - 0.01,
            round(
                0.38
                + (0.12 if title else 0.0)
                + (0.08 if description else 0.0)
                + (0.06 if classification.business_domain else 0.0),
                4,
            ),
        )

        return ResolveResult(
            input_entity_name=request.entity_name,
            normalized_entity_name=normalized_name,
            wikidata_id=None,
            wikipedia_title=None,
            industry=[],
            business_domain=classification.business_domain,
            country=self._normalized_country_display(request.country_hint),
            official_website=official_url,
            confidence_score=score,
            confidence_band=self._confidence_band(score),
            resolution_method="website_hint_metadata_fallback",
            raw_source_fields=RawSourceFields(
                description=description,
                claims_used=[],
                summary=description,
                website_title=title,
                score_components={
                    "website_hint_present": 0.38,
                    "title_present": 0.12 if title else 0.0,
                    "description_present": 0.08 if description else 0.0,
                    "domain_classified": 0.06 if classification.business_domain else 0.0,
                },
                source="website",
            ),
            review_required=True,
        )

    async def _evaluate_candidates(
        self,
        request: ResolveRequest,
        match_text: str,
        candidates: list[SearchCandidate],
    ) -> list[CandidateEvaluation]:
        evaluations: list[CandidateEvaluation] = []
        for candidate in candidates:
            entity = await self._wikidata.fetch_entity(candidate.entity_id)
            if entity is None:
                continue

            components = self._score_candidate(
                request=request,
                match_text=match_text,
                entity=entity,
            )
            score = round(sum(components.values()), 4)
            evaluations.append(
                CandidateEvaluation(
                    candidate=candidate,
                    entity=entity,
                    score=score,
                    band=self._confidence_band(score),
                    components=components,
                )
            )
        return evaluations

    def _score_candidate(
        self,
        *,
        request: ResolveRequest,
        match_text: str,
        entity: ResolvedEntityData,
    ) -> dict[str, float]:
        weights = self._domain_mapper.weights
        label_text = entity.label.lower()
        aliases = [alias.lower() for alias in entity.aliases]
        description = (entity.description or "").lower()

        exact_match = 1.0 if label_text == match_text else 0.0
        alias_overlap_score = max(
            [fuzz.token_set_ratio(match_text, alias) / 100 for alias in [label_text, *aliases]]
        )
        fuzzy_score = fuzz.token_set_ratio(match_text, label_text) / 100

        description_relevance = 0.0
        if description:
            query_tokens = set(match_text.split())
            description_tokens = set(description.split())
            overlap = len(query_tokens.intersection(description_tokens))
            description_relevance = min(1.0, overlap / max(len(query_tokens), 1))
            if any(keyword in description for keyword in self._domain_mapper.description_keywords):
                description_relevance = min(1.0, description_relevance + 0.25)
            if exact_match and description_relevance < 0.5:
                description_relevance = 0.5

        country_consistency = self._country_score(request.country_hint, entity.countries, description)
        website_consistency = self._website_score(request.website_hint, entity.official_website)

        components = {
            "exact_label_match": round(exact_match * weights["exact_label_match"], 4),
            "alias_overlap": round(alias_overlap_score * weights["alias_overlap"], 4),
            "fuzzy_label_match": round(fuzzy_score * weights["fuzzy_label_match"], 4),
            "description_relevance": round(
                description_relevance * weights["description_relevance"], 4
            ),
            "country_consistency": round(
                country_consistency * weights["country_consistency"], 4
            ),
            "website_consistency": round(
                website_consistency * weights["website_consistency"], 4
            ),
            "industry_presence": round(
                (1.0 if entity.industries else 0.0) * weights["industry_presence"], 4
            ),
            "website_presence": round(
                (1.0 if entity.official_website else 0.0) * weights["website_presence"], 4
            ),
        }
        return components

    @staticmethod
    def _country_score(
        country_hint: str | None,
        countries: list[str],
        description: str,
    ) -> float:
        if not country_hint:
            return 0.5 if countries else 0.0

        expected_values = EntityResolverService._country_variants(country_hint)
        haystacks = [country.lower() for country in countries]
        if any(value in haystacks for value in expected_values):
            return 1.0
        if any(value in description for value in expected_values):
            return 0.7
        return 0.0

    @staticmethod
    def _website_score(website_hint: str | None, official_website: str | None) -> float:
        if not official_website:
            return 0.0
        if not website_hint:
            return 0.5

        hint_host = urlparse(
            website_hint if website_hint.startswith(("http://", "https://")) else f"https://{website_hint}"
        ).netloc.lower()
        official_host = urlparse(official_website).netloc.lower()
        if hint_host == official_host:
            return 1.0
        if hint_host and hint_host in official_host:
            return 0.85
        if official_host and official_host in hint_host:
            return 0.75
        return 0.0

    def _empty_result(self, request: ResolveRequest, normalized_name: str) -> ResolveResult:
        return ResolveResult(
            input_entity_name=request.entity_name,
            normalized_entity_name=normalized_name,
            wikidata_id=None,
            wikipedia_title=None,
            industry=[],
            business_domain=[],
            country=None,
            official_website=None,
            confidence_score=0.0,
            confidence_band="low",
            resolution_method="unresolved",
            raw_source_fields=RawSourceFields(source="none"),
            review_required=True,
        )

    def _cache_lookup_result(
        self, request: ResolveRequest, normalized_name: str
    ) -> dict[str, Any] | None:
        cache_key = self._result_cache_key(request, normalized_name)
        return self._cache.get_json("resolved_result", cache_key)

    def _cache_result(self, request: ResolveRequest, result: ResolveResult) -> None:
        normalized_name = normalize_entity_name(request.entity_name).cleaned
        cache_key = self._result_cache_key(request, normalized_name)
        self._cache.set_json(
            "resolved_result",
            cache_key,
            result.model_dump(),
            ttl_seconds=self._settings.cache_ttl_seconds,
        )

    @staticmethod
    def _result_cache_key(request: ResolveRequest, normalized_name: str) -> str:
        return sha256(
            f"{_CACHE_VERSION}|{request.entity_name}|{request.country_hint}|{request.website_hint}|{normalized_name}".encode(
                "utf-8"
            )
        ).hexdigest()

    def _log_unresolved(self, request: ResolveRequest, result: ResolveResult) -> None:
        append_jsonl(
            self._settings.unresolved_log_path,
            {
                "entity_name": request.entity_name,
                "country_hint": request.country_hint,
                "website_hint": request.website_hint,
                "confidence_score": result.confidence_score,
                "confidence_band": result.confidence_band,
                "resolution_method": result.resolution_method,
            },
        )
        LOGGER.info("Logged unresolved entity", extra={"entity_name": request.entity_name})

    def _confidence_band(self, score: float) -> str:
        if score >= self._settings.high_confidence_threshold:
            return "high"
        if score >= self._settings.medium_confidence_threshold:
            return "medium"
        return "low"

    def _pick_best_result(
        self,
        *,
        request: ResolveRequest,
        normalized_name: str,
        wikidata_result: ResolveResult | None,
        fallback_result: ResolveResult | None,
        website_result: ResolveResult | None,
    ) -> ResolveResult:
        candidates = [
            item
            for item in (wikidata_result, website_result, fallback_result)
            if item is not None
        ]
        if candidates:
            return max(candidates, key=lambda item: item.confidence_score)
        return self._empty_result(request, normalized_name)

    @staticmethod
    def _country_variants(country_hint: str) -> list[str]:
        normalized = country_hint.strip().lower()
        if not normalized:
            return []
        key = normalized.upper()
        variants = _COUNTRY_SYNONYMS.get(key)
        if variants:
            return variants
        if normalized in {"india", "republic of india"}:
            return _COUNTRY_SYNONYMS["IN"]
        if normalized in {"united kingdom", "great britain", "britain", "uk", "england"}:
            return _COUNTRY_SYNONYMS["GB"]
        if normalized in {"united states", "usa", "united states of america", "america"}:
            return _COUNTRY_SYNONYMS["US"]
        return [normalized]

    @staticmethod
    def _normalized_country_display(country_hint: str | None) -> str | None:
        if not country_hint:
            return None
        variants = EntityResolverService._country_variants(country_hint)
        if "india" in variants:
            return "India"
        if "united kingdom" in variants:
            return "United Kingdom"
        if "united states" in variants:
            return "United States"
        return country_hint.strip().title()

    def _should_reject_wikipedia_page(
        self,
        *,
        request: ResolveRequest,
        title: str,
        snippet: str | None,
        summary: str | None,
        title_score: float,
    ) -> bool:
        if title_score < 0.6:
            return True

        combined = " ".join(filter(None, [title, snippet, summary])).lower()
        if any(term in combined for term in _PERSON_LIKE_TERMS):
            return True

        if request.website_hint:
            website_tokens = set(
                normalize_entity_name(urlparse(
                    request.website_hint
                    if request.website_hint.startswith(("http://", "https://"))
                    else f"https://{request.website_hint}"
                ).netloc).tokens
            )
            title_tokens = set(normalize_entity_name(title).tokens)
            if website_tokens and title_tokens and not website_tokens.intersection(title_tokens):
                return True

        return False

    @staticmethod
    def _website_brand_name(title: str | None, website_url: str) -> str:
        if title:
            primary = re.split(r"[|:\-]", title, maxsplit=1)[0].strip()
            normalized = normalize_entity_name(primary).cleaned
            if normalized:
                return normalized
        host = urlparse(
            website_url if website_url.startswith(("http://", "https://")) else f"https://{website_url}"
        ).netloc
        return normalize_entity_name(host).cleaned
