"""Public API schemas."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


class ResolveRequest(BaseModel):
    """Single-entity resolution request."""

    entity_name: str = Field(..., min_length=1, examples=["Funding Circle"])
    country_hint: str | None = Field(default=None, examples=["GB"])
    website_hint: str | None = Field(default=None, examples=["https://www.fundingcircle.com"])

    @field_validator("country_hint", "website_hint", mode="before")
    @classmethod
    def empty_strings_to_none(cls, value: str | None) -> str | None:
        """Treat blank optional inputs as nulls."""

        if value is None:
            return None
        stripped = value.strip()
        return stripped or None


class RawSourceFields(BaseModel):
    """Source fields retained for observability and review."""

    description: str | None = None
    claims_used: list[str] = Field(default_factory=list)
    aliases: list[str] = Field(default_factory=list)
    instance_of: list[str] = Field(default_factory=list)
    countries: list[str] = Field(default_factory=list)
    parent_organization: str | None = None
    summary: str | None = None
    website_title: str | None = None
    score_components: dict[str, float] = Field(default_factory=dict)
    source: str | None = None


class ResolveResult(BaseModel):
    """Resolution result returned by the API."""

    input_entity_name: str
    normalized_entity_name: str | None = None
    wikidata_id: str | None = None
    wikipedia_title: str | None = None
    industry: list[str] = Field(default_factory=list)
    business_domain: list[str] = Field(default_factory=list)
    country: str | None = None
    official_website: str | None = None
    confidence_score: float = 0.0
    confidence_band: Literal["high", "medium", "low"] = "low"
    resolution_method: str
    raw_source_fields: RawSourceFields
    review_required: bool = True


class BatchResolveRequest(BaseModel):
    """Batch request wrapper."""

    items: list[ResolveRequest] = Field(..., min_length=1)


class BatchResolveResponse(BaseModel):
    """Batch response wrapper."""

    results: list[ResolveResult]


class DomainClassificationRequest(BaseModel):
    """Rule-based domain classification request."""

    entity_name: str | None = None
    industries: list[str] = Field(default_factory=list)
    description: str | None = None
    summary: str | None = None


class DomainClassificationResponse(BaseModel):
    """Rule-based domain classification response."""

    business_domain: list[str] = Field(default_factory=list)
    matched_terms: list[str] = Field(default_factory=list)


class MappingRule(BaseModel):
    """Exposed mapping rule representation."""

    match_terms: list[str]
    business_domains: list[str]


class MappingsResponse(BaseModel):
    """Response for GET /mappings."""

    industry_mappings: list[MappingRule]
    summary_keyword_mappings: list[MappingRule]


class HealthResponse(BaseModel):
    """Liveness response."""

    status: str = "ok"


class ErrorResponse(BaseModel):
    """Structured error payload."""

    error: str
    detail: str | dict[str, Any]
