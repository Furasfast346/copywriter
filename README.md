# Product Copywriter

[![CI](https://github.com/Furasfast346/copywriter/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Furasfast346/copywriter/actions/workflows/ci.yml)

An LLM-assisted editor for Russian-language B2B product descriptions. The model drafts copy; the service validates the output and builds the specification table from the original input.

**Python · FastAPI · Gemini · Pydantic · Docker**

## Try it

```bash
docker compose up --build
```

Open [the editor](http://localhost:8000) or [Swagger](http://localhost:8000/docs). Draft auditing works without a model key. To enable generation, set `GEMINI_API_KEY` and optionally `GEMINI_MODEL` in the environment before starting Compose.

## Generation pipeline

```mermaid
flowchart LR
    P[Product input] --> M[Gemini draft]
    M --> V[Validation]
    V -->|Warnings| R[One repair attempt]
    R --> N[Normalize result]
    V -->|No warnings| N
    P --> S[Original specifications]
    S --> N
    N --> H[Editor review]
```

- Structured product descriptions and search phrases.
- Checks for length, duplicate queries and unsupported numerical values.
- At most one model repair attempt per product.
- Batch generation for 1–10 products with individual failure results.
- Model-free validation of an existing draft.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| POST | /api/generate | Generate a product card |
| POST | /api/generate/markdown | Export a draft as Markdown |
| POST | /api/generate/batch | Generate a small catalog |
| POST | /api/audit | Validate an existing draft |
| GET | /health | Health check |

Example batch request:

```json
{"products": [{"name": "Манометр"}, {"name": "Термометр"}]}
```

For offline auditing, send `product` and `draft` using the schemas in Swagger. The response includes warnings and a normalized card; `passed` means the initial checks produced no warnings.

## Development

```bash
cd ai_product_copywriter_ready
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python run.py
```

```bash
python -m pytest -q
python -m app.evaluate
# Optional live evaluation (uses Gemini quota)
python -m app.evaluate --live
```

CI runs regression tests, offline evaluation and a container smoke test. The optional live evaluation measures generation time, errors and warnings.

## Trade-offs

Numerical checks are heuristic: they cannot establish factual accuracy or correct units. Every draft needs editorial review. Batch calls are sequential and repeat requests consume additional quota.

[Подробная документация на русском](ai_product_copywriter_ready/README.md)
