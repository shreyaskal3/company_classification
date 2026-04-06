"""Internal domain models used by the resolver pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class NormalizedInput:
    """Normalized representation of a user-supplied entity string."""

    raw: str
    cleaned: str
    match_text: str
    tokens: list[str]


@dataclass(slots=True)
class SearchCandidate:
    """Candidate returned by a search source before full entity resolution."""

    entity_id: str
    label: str
    description: str | None = None
    aliases: list[str] = field(default_factory=list)
    source: str = "wikidata"


@dataclass(slots=True)
class ResolvedEntityData:
    """Structured fields extracted from Wikidata or Wikipedia."""

    entity_id: str | None
    label: str
    description: str | None
    aliases: list[str]
    instance_of: list[str]
    industries: list[str]
    countries: list[str]
    official_website: str | None
    parent_organization: str | None
    wikipedia_title: str | None
    claims_used: list[str]
    raw_source_fields: dict[str, Any]
    resolution_method: str


@dataclass(slots=True)
class CandidateEvaluation:
    """A ranked candidate enriched with a transparent score breakdown."""

    candidate: SearchCandidate
    entity: ResolvedEntityData
    score: float
    band: str
    components: dict[str, float]

