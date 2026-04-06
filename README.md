# entity-category-api

`entity-category-api` is a FastAPI service that resolves company or entity names into normalized business categories using Wikidata as the primary source and Wikipedia as a review-oriented fallback.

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

## Environment Variables

See [`.env.example`](.env.example).

Important settings:

- `ENTITY_CATEGORY_API_CACHE_PATH`
- `ENTITY_CATEGORY_API_UNRESOLVED_LOG_PATH`
- `ENTITY_CATEGORY_API_REQUEST_TIMEOUT_SECONDS`
- `ENTITY_CATEGORY_API_RETRY_ATTEMPTS`
- `ENTITY_CATEGORY_API_REVIEW_THRESHOLD`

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
