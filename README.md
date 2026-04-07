# entity-category-api

`entity-category-api` is a FastAPI service and installable Python package that resolves company or entity names into normalized business categories using Wikidata as the primary source and Wikipedia as a review-oriented fallback.

## Install As A Package

From PyPI-compatible packaging metadata:

```bash
pip install .
```

Or directly from GitHub:

```bash
pip install git+https://github.com/shreyaskal3/company_classification.git
```

After installation, you can use either the Python API or the bundled CLI.

### Python usage

```python
from entity_category_api import resolve_entity

result = resolve_entity(
    "Funding Circle",
    country_hint="GB",
    website_hint="https://www.fundingcircle.com",
)

print(result.normalized_entity_name)
print(result.business_domain)
```

For longer-lived processes, reuse a resolver instance:

```python
from entity_category_api import create_resolver, DomainClassificationRequest

resolver = create_resolver()
response = resolver.classify_domain(
    DomainClassificationRequest(
        industries=["software company"],
        description="Enterprise AI platform",
    )
)
```

### CLI usage

Resolve one entity:

```bash
entity-category-api-resolve "Arya ai" --country-hint IN --website-hint arya.ai
```

Run the API server:

```bash
entity-category-api-server
```

## What It Returns

For each entity, the API returns:

- `normalized_entity_name`
- `wikidata_id`
- `wikipedia_title`
- `industry`
- `business_domain`
- `country`
- `official_website`
- `confidence_score`
- `confidence_band`
- `resolution_method`
- `raw_source_fields`
- `review_required`

## Architecture

The service follows a staged resolution pipeline:

1. `app/services/normalizer.py`
   Normalizes noisy merchant or company text into a cleaner search candidate.
2. `app/clients/wikidata.py`
   Searches Wikidata and fetches structured entity data from item claims.
3. `app/services/resolver.py`
   Ranks candidates, computes transparent confidence scores, applies fallback logic, and logs unresolved entities.
4. `app/mappers/domain_mapper.py`
   Maps raw Wikidata industries and textual fallback hints into normalized `business_domain` values.
5. `app/services/cache.py`
   Caches search responses, entity details, and resolved outputs in SQLite.
6. `entity_category_api/`
   Exposes the public package namespace, package resources, and CLI entrypoints.

## Project Layout

```text
app/
  main.py
  api/
  clients/
  mappers/
  models/
  services/
  utils/
config/
docker/
entity_category_api/
scripts/
tests/
```

## Resolution Flow

### 1. Normalize input

Examples:

- `Canva* 04414-24908` -> `Canva`
- `AVIVA LIFE BPL02LG08-021V06` -> `Aviva Life`
- `WWW.IWOCA.CO.UK` -> `Iwoca`

### 2. Wikidata search

The resolver calls the Wikidata `wbsearchentities` API and inspects the top candidates.

### 3. Structured entity fetch

For candidates, the resolver fetches item data and extracts:

- label
- description
- aliases
- `instance of` (`P31`)
- industry (`P452`)
- country (`P17`, `P495`)
- official website (`P856`)
- parent organization (`P749`)
- English Wikipedia sitelink

### 4. Categorization mapping

The service maps source labels into normalized internal business domains using [`config/domain_mappings.json`](config/domain_mappings.json).

### 5. Wikipedia fallback

If Wikidata does not produce a strong structured match, the resolver falls back to Wikipedia search and summary extraction. Fallback results are capped below the automated review threshold so they remain review candidates.

## Confidence Scoring

The score is a weighted sum of:

- exact label match
- alias overlap
- fuzzy label match
- description relevance
- country consistency
- website consistency
- industry presence
- official website presence

Confidence bands:

- `high`
- `medium`
- `low`

Thresholds and weights are configurable through:

- [`config/resolver_config.json`](config/resolver_config.json)
- [`config/domain_mappings.json`](config/domain_mappings.json)

## API Endpoints

### `GET /health`

```bash
curl http://localhost:8000/health
```

### `POST /resolve`

```bash
curl -X POST http://localhost:8000/resolve \
  -H "Content-Type: application/json" \
  -d '{
    "entity_name": "Funding Circle",
    "country_hint": "GB",
    "website_hint": null
  }'
```

`country_hint` accepts common country names and common ISO-style forms such as `GB`, `UK`, `US`, `USA`, `IN`, `IND`, and `India`.

Sample response:

```json
{
  "input_entity_name": "Funding Circle",
  "normalized_entity_name": "Funding Circle",
  "wikidata_id": "Qxxxxx",
  "wikipedia_title": "Funding Circle",
  "industry": ["peer-to-peer lending company", "financial technology"],
  "business_domain": ["financial services", "lending", "fintech"],
  "country": "United Kingdom",
  "official_website": "https://www.fundingcircle.com",
  "confidence_score": 0.92,
  "confidence_band": "high",
  "resolution_method": "wikidata_search_then_entity_fetch",
  "raw_source_fields": {
    "description": "British financial technology company focused on peer-to-peer lending for businesses.",
    "claims_used": ["P31", "P452", "P856", "P17"],
    "aliases": ["Funding Circle Holdings"],
    "instance_of": ["financial technology company"],
    "countries": ["United Kingdom"],
    "parent_organization": null,
    "summary": null,
    "score_components": {
      "exact_label_match": 0.28,
      "alias_overlap": 0.14,
      "fuzzy_label_match": 0.22,
      "description_relevance": 0.1,
      "country_consistency": 0.1,
      "website_consistency": 0.1,
      "industry_presence": 0.03,
      "website_presence": 0.03
    },
    "source": "wikidata"
  },
  "review_required": false
}
```

### `POST /batch-resolve`

```bash
curl -X POST http://localhost:8000/batch-resolve \
  -H "Content-Type: application/json" \
  -d '{
    "items": [
      {"entity_name": "Canva"},
      {"entity_name": "AVIVA LIFE BPL02LG08-021V06", "country_hint": "GB"}
    ]
  }'
```

### `GET /mappings`

```bash
curl http://localhost:8000/mappings
```

### `POST /classify-domain`

```bash
curl -X POST http://localhost:8000/classify-domain \
  -H "Content-Type: application/json" \
  -d '{
    "industries": ["insurance company"],
    "description": "A multinational insurer."
  }'
```

## Local Setup

Python `3.11+` is required.

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
cp .env.example .env
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

## One-Time GitHub Packaging Setup

The repo now includes a GitHub Actions workflow at [package.yml](/Users/shreyaskale/Afolder/github/company_classification/.github/workflows/package.yml) that:

- runs tests on every push and pull request
- builds a wheel and source distribution on pushes to `main`
- publishes to PyPI when you push a version tag like `v0.1.1`
- can also publish manually from the GitHub Actions UI

One-time setup:

1. Create a PyPI API token.
2. In GitHub, add a repository secret named `PYPI_API_TOKEN`.
3. Optionally create a GitHub environment named `pypi` if you want approval controls.

Release flow after that:

```bash
git tag v0.1.1
git push origin v0.1.1
```

That tag will trigger the publish job automatically.

## Environment Variables

See [`.env.example`](.env.example).

Important settings:

- `ENTITY_CATEGORY_API_CACHE_PATH`
- `ENTITY_CATEGORY_API_UNRESOLVED_LOG_PATH`
- `ENTITY_CATEGORY_API_REQUEST_TIMEOUT_SECONDS`
- `ENTITY_CATEGORY_API_RETRY_ATTEMPTS`
- `ENTITY_CATEGORY_API_REVIEW_THRESHOLD`
- `ENTITY_CATEGORY_API_USER_AGENT`
- `ENTITY_CATEGORY_API_CONTACT_EMAIL`

If you are calling Wikidata from notebooks, Colab, or other hosted environments and see `403 Forbidden`, set a descriptive user agent before importing the package:

```python
import os

os.environ["ENTITY_CATEGORY_API_USER_AGENT"] = (
    "entity-category-api/0.1.0 (+https://github.com/shreyaskal3/company_classification)"
)
os.environ["ENTITY_CATEGORY_API_CONTACT_EMAIL"] = "you@example.com"
```

## Docker

Build:

```bash
docker build -f docker/Dockerfile -t entity-category-api .
```

Run:

```bash
docker run --rm -p 8000:8000 entity-category-api
```

## Testing

```bash
pytest
```

The test suite covers:

- exact known companies: Canva, Aviva, Funding Circle
- ambiguous names
- noisy merchant strings
- unknown entities
- low-confidence fallback behavior

## Merchant Text Demo Script

[`scripts/merchant_demo.py`](scripts/merchant_demo.py) shows how to call the resolver on transaction-like merchant text from a CSV or inline list.
