"""Mapping logic from source labels and summaries into normalized domains."""

from __future__ import annotations

import json
from pathlib import Path

from app.models.schemas import DomainClassificationResponse, MappingsResponse, MappingRule


class DomainMapper:
    """Rule-based mapper for industries, entity descriptions, and fallback summaries."""

    def __init__(self, mapping_path: Path) -> None:
        with mapping_path.open("r", encoding="utf-8") as handle:
            config = json.load(handle)

        self._industry_mappings = config["industry_mappings"]
        self._summary_keyword_mappings = config["summary_keyword_mappings"]
        self.description_keywords = list(config.get("description_keywords", []))
        self.weights = dict(config.get("weights", {}))

    def classify(
        self,
        *,
        industries: list[str],
        description: str | None = None,
        summary: str | None = None,
        instance_of: list[str] | None = None,
    ) -> DomainClassificationResponse:
        """Map structured and unstructured hints into normalized domains."""

        matched_terms: list[str] = []
        business_domains: list[str] = []
        haystacks = [*industries, *(instance_of or [])]
        text_blob = " ".join(filter(None, [description, summary])).lower()

        for rule in self._industry_mappings:
            if self._rule_matches(rule["match_terms"], haystacks):
                matched_terms.extend(term for term in rule["match_terms"] if term not in matched_terms)
                business_domains.extend(
                    domain
                    for domain in rule["business_domains"]
                    if domain not in business_domains
                )

        for rule in self._summary_keyword_mappings:
            if any(term in text_blob for term in rule["match_terms"]):
                matched_terms.extend(term for term in rule["match_terms"] if term not in matched_terms)
                business_domains.extend(
                    domain
                    for domain in rule["business_domains"]
                    if domain not in business_domains
                )

        return DomainClassificationResponse(
            business_domain=business_domains,
            matched_terms=matched_terms,
        )

    def mappings_response(self) -> MappingsResponse:
        """Expose the loaded mapping configuration."""

        return MappingsResponse(
            industry_mappings=[MappingRule(**rule) for rule in self._industry_mappings],
            summary_keyword_mappings=[
                MappingRule(**rule) for rule in self._summary_keyword_mappings
            ],
        )

    @staticmethod
    def _rule_matches(match_terms: list[str], values: list[str]) -> bool:
        lowered_values = [value.lower() for value in values]
        return any(term in value for term in match_terms for value in lowered_values)
