"""API smoke tests."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.api.dependencies import get_resolver_service
from app.main import create_app
from app.services.resolver import EntityResolverService
from app.utils.settings import Settings


def test_health_endpoint(test_settings: Settings) -> None:
    app = create_app(test_settings)
    with TestClient(app) as client:
        response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_resolve_endpoint(
    test_settings: Settings,
    resolver_service: EntityResolverService,
) -> None:
    app = create_app(test_settings)
    app.dependency_overrides[get_resolver_service] = lambda: resolver_service

    with TestClient(app) as client:
        response = client.post(
            "/resolve",
            json={"entity_name": "Canva* 04414-24908"},
        )

    assert response.status_code == 200
    payload = response.json()
    assert payload["normalized_entity_name"] == "Canva"
    assert payload["wikidata_id"] == "QCANVA"


def test_batch_resolve_endpoint(
    test_settings: Settings,
    resolver_service: EntityResolverService,
) -> None:
    app = create_app(test_settings)
    app.dependency_overrides[get_resolver_service] = lambda: resolver_service

    with TestClient(app) as client:
        response = client.post(
            "/batch-resolve",
            json={
                "items": [
                    {"entity_name": "Canva"},
                    {"entity_name": "Unknown Merchant"},
                ]
            },
        )

    assert response.status_code == 200
    payload = response.json()
    assert len(payload["results"]) == 2
    assert payload["results"][0]["wikidata_id"] == "QCANVA"
    assert payload["results"][1]["review_required"] is True
