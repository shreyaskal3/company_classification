"""Tests for the resolver pipeline."""

from __future__ import annotations

import pytest

from app.models.schemas import DomainClassificationRequest, ResolveRequest
from app.services.resolver import EntityResolverService


@pytest.mark.asyncio
async def test_exact_company_resolution_for_canva(
    resolver_service: EntityResolverService,
) -> None:
    result = await resolver_service.resolve(ResolveRequest(entity_name="Canva"))
    assert result.normalized_entity_name == "Canva"
    assert result.wikidata_id == "QCANVA"
    assert "software" in result.business_domain
    assert result.review_required is False
    assert result.confidence_band == "high"


@pytest.mark.asyncio
async def test_exact_company_resolution_for_aviva(
    resolver_service: EntityResolverService,
) -> None:
    result = await resolver_service.resolve(ResolveRequest(entity_name="Aviva", country_hint="GB"))
    assert result.normalized_entity_name == "Aviva"
    assert result.country == "United Kingdom"
    assert "insurance" in result.business_domain
    assert result.review_required is False


@pytest.mark.asyncio
async def test_exact_company_resolution_for_funding_circle(
    resolver_service: EntityResolverService,
) -> None:
    result = await resolver_service.resolve(
        ResolveRequest(
            entity_name="Funding Circle",
            country_hint="GB",
            website_hint="https://www.fundingcircle.com",
        )
    )
    assert result.wikidata_id == "QFUNDING"
    assert result.wikipedia_title == "Funding Circle"
    assert "peer-to-peer lending company" in result.industry
    assert "lending" in result.business_domain
    assert result.review_required is False
    assert result.confidence_score >= 0.9


@pytest.mark.asyncio
async def test_ambiguous_name_uses_country_hint(
    resolver_service: EntityResolverService,
) -> None:
    result = await resolver_service.resolve(
        ResolveRequest(entity_name="Apple", country_hint="US")
    )
    assert result.wikidata_id == "QAPPLE_INC"
    assert result.country == "United States"


@pytest.mark.asyncio
async def test_noisy_website_name_resolves_to_iwoca(
    resolver_service: EntityResolverService,
) -> None:
    result = await resolver_service.resolve(
        ResolveRequest(entity_name="WWW.IWOCA.CO.UK", website_hint="https://www.iwoca.co.uk")
    )
    assert result.wikidata_id == "QIWOCA"
    assert result.normalized_entity_name == "Iwoca"
    assert "fintech" in result.business_domain


@pytest.mark.asyncio
async def test_unknown_entity_uses_fallback_and_requires_review(
    resolver_service: EntityResolverService,
) -> None:
    result = await resolver_service.resolve(ResolveRequest(entity_name="Unknown Merchant"))
    assert result.resolution_method == "wikipedia_search_fallback"
    assert result.review_required is True
    assert "retail" in result.business_domain


@pytest.mark.asyncio
async def test_low_confidence_fallback_behavior(
    resolver_service: EntityResolverService,
) -> None:
    result = await resolver_service.resolve(ResolveRequest(entity_name="Made Up Entity"))
    assert result.review_required is True
    assert result.confidence_band in {"low", "medium"}
    assert result.resolution_method in {"wikipedia_search_fallback", "unresolved"}


@pytest.mark.asyncio
async def test_website_hint_beats_bad_wikipedia_person_fallback(
    resolver_service: EntityResolverService,
) -> None:
    result = await resolver_service.resolve(
        ResolveRequest(
            entity_name="Arya ai",
            country_hint="IN",
            website_hint="arya.ai",
        )
    )
    assert result.normalized_entity_name == "Arya"
    assert result.resolution_method == "website_hint_metadata_fallback"
    assert result.official_website == "https://arya.ai"
    assert result.country == "India"
    assert "software" in result.business_domain or "financial services" in result.business_domain


def test_classify_domain_endpoint_logic(
    resolver_service: EntityResolverService,
) -> None:
    response = resolver_service.classify_domain(
        DomainClassificationRequest(
            industries=["insurance company"],
            description="A multinational insurer.",
        )
    )
    assert response.business_domain == ["insurance"]
