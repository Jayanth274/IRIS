# IRIS — Industrial Knowledge Intelligence (Project Summary)

This README is the single-source, project-level overview for teammates (Frontend, Integration, ML) describing the Backend, Embeddings, and KG Driver subsystems, how they connect, developer run & test instructions, and outstanding action items.

--

## 1. Purpose
IRIS is a lightweight knowledge assistant for industrial case data. This repository contains:
- Backend (FastAPI) that exposes case submission and decision logging endpoints.
- Embeddings service (sentence-transformers) to compute 384-d vectors for textual descriptions.
- KG Driver (Postgres-backed) to store and query case records.

This document focuses on the components you (Mohiddin) own and how they integrate with frontend, orchestrator/integration, and ML teams.

## 2. High-level architecture

- Frontend -> Backend (HTTP)
- Backend uses:
	- Services/embeddings for vectorization and ranking
	- Services/kg_driver for structured filtering and persistent storage

Flow summary:
1. Client POST /cases with `equipment_type`, `failure_mode`, `description`.
2. Backend filters rows by `equipment_type` & `failure_mode` (structured SQL filter).
3. Backend computes embedding for incoming `description`.
4. Backend ranks candidates by cosine similarity and assigns a `confidence_band`.
5. Client displays `matches`.
6. If user logs a decision, client POSTs to `/cases/{case_id}/decision` and backend writes/upserts a `CaseRecord`.

## 3. Stack
- Python 3.12
- FastAPI + Uvicorn
- PostgreSQL 13.x (local, no Docker)
- psycopg2-binary (connection pool)
- sentence-transformers (model: `all-MiniLM-L6-v2`, 384-dim)
- python-dotenv for `.env` support
- pytest for tests

## 4. Key files & responsibilities (ownership scope)

You own the following paths and files (do not touch other teammates' folders):

- Backend/app/
	- `main.py` — app setup; `load_dotenv()` at top
	- `routes/case_routes.py` — POST /cases and POST /cases/{case_id}/decision (thin)
	- `routes/health.py` — GET /health
	- `controllers/case_controller.py` — business logic (filter, embed, rank, write)
	- `middleware/error_handler.py` — consistent error JSON
	- `requirements.txt` — Backend dependency list
	- `scripts/test_api_calls.py` — small endpoint tester

- Services/embeddings/
	- `config.py` — MODEL_NAME, VECTOR_DIM, thresholds
	- `embedder.py` — lazy-loaded SentenceTransformer & `embed(text)`
	- `similarity.py` — `score()` and `rank_candidates()`; confidence bands

- Services/kg_driver/
	- `connection.py` — pooled DB connections
	- `models.py` — `CaseRecord` dataclass
	- `queries.py` — `filter_cases(equipment_type, failure_mode)`
	- `write_back.py` — `write_case(case)` using `ON CONFLICT (case_id) DO UPDATE`
	- `schema.sql` — `cases` table; currently uses `FLOAT8[]` for embedding vectors

- Contracts/
	- `api_contracts.md` — frozen API contract for Frontend & Orchestrator
	- `kg_driver_interface.md` and `embeddings_interface.md` — interface contracts (do not change without coordination)

- scripts/
	- `check_db_connection.py` — root-level DB sanity check script

- Tests/
	- `test_embeddings.py`, `test_embeddings_unit.py`
	- `test_kg_driver.py`, `test_kg_driver_unit.py`

## 5. Database schema

`Services/kg_driver/schema.sql` creates a `cases` table:

- `case_id TEXT PRIMARY KEY`
- `equipment_type TEXT NOT NULL`
- `failure_mode TEXT NOT NULL`
- `description TEXT NOT NULL`
- `resolution TEXT`
- `embedding_vector FLOAT8[]` (double precision array)
- `timestamp TIMESTAMP DEFAULT NOW()`

Index: `(equipment_type, failure_mode)` for fast pre-filtering.

Note: pgvector extension is commented out in the schema because it isn't installed locally. If you enable pgvector in the DB, we can migrate to `VECTOR(384)` and add appropriate indexes.

## 6. API contract (exact)

See `Contracts/api_contracts.md` for the canonical API contract. Quick reference:

- POST /cases
	- Request: `{ equipment_type, failure_mode, description }`
	- Response: `{ query_vector: [float...], matches: [ { case_id, similarity_score, confidence_band, description, resolution } ] }`

- POST /cases/{case_id}/decision
	- Request: `{ equipment_type, failure_mode, description, resolution }`
	- Response: `{ status: 'logged', case_id }`

- Error responses must be `500 { error: true, message: str }`

Routes intentionally keep business logic in controllers (not in routes).

## 7. How embeddings work

- `Services/embeddings/embedder.py` exposes `embed(text: str) -> list[float]`:
	- Validates non-empty input (raises `ValueError` if empty/whitespace).
	- Lazy-loads `SentenceTransformer(MODEL_NAME)` once.
	- Returns a 384-dim list of floats.

- `Services/embeddings/similarity.py` exposes:
	- `score(a,b)` — cosine similarity (0..1)
	- `_confidence_band(s)` — 'no_match', 'candidate', 'strong_match' using thresholds
	- `rank_candidates(query_vector, candidates)` — adds `similarity_score` and `confidence_band`, sorts descending, uses L2 distance tiebreaker

## 8. Run & test instructions (developer)

Install backend deps:
```
py -3.12 -m pip install -r Backend/app/requirements.txt
```

Set env vars or rely on `Backend/app/.env` (do not overwrite it):
```
$Env:PG_HOST='localhost'; $Env:PG_PORT='5432'; $Env:PG_DB='iris_db'; $Env:PG_USER='postgres'; $Env:PG_PASSWORD='Mohid@123'
```

DB check:
```
py -3.12 scripts/check_db_connection.py
# -> DB CONNECTION OK
```

Run tests:
```
py -3.12 -m pytest Tests/ -v
```

Run server (dev):
```
py -3.12 -m uvicorn Backend.app.main:app --reload
```

API manual test examples (PowerShell):
```
# GET health
Invoke-RestMethod -Uri http://127.0.0.1:8000/health

# POST /cases
$body = @{ equipment_type='Centrifugal Pump'; failure_mode='Bearing wear'; description='bearing wear detected on pump P-204' } | ConvertTo-Json
Invoke-RestMethod -Uri http://127.0.0.1:8000/cases -Method POST -Body $body -ContentType 'application/json'

# POST decision
$body2 = @{ equipment_type='Centrifugal Pump'; failure_mode='Bearing wear'; description='bearing wear detected'; resolution='replaced bearing' } | ConvertTo-Json
Invoke-RestMethod -Uri http://127.0.0.1:8000/cases/test123/decision -Method POST -Body $body2 -ContentType 'application/json'
```

## 9. Tests & CI notes

- The `Tests/` suite includes embedding and kg_driver tests. `test_kg_driver.py` cleans up inserted rows.
- All tests passed in local verification.

## 10. Outstanding decisions & action items

1. Create a dedicated DB user (recommended): I can prepare SQL for creating `iris_user` and grant privileges.
2. Decide whether to remove `query_vector` from `/cases` responses (reduces payload; I left it for debugging).
3. Decide on enabling `pgvector` (requires DB extension installation and schema migration).
4. Confirm thresholds (`0.6` / `0.85`) for confidence bands or request tuning.

## 11. Notes for teammates

- Frontend: use `Contracts/api_contracts.md` strictly. Expect `matches` array in `/cases`.
- Integration: ensure env vars for DB and optional `HF_TOKEN` are provided in runtime environments.
- ML: embeddings use `all-MiniLM-L6-v2`. If you change the model, update `Services/embeddings/config.py` and validate vector dim.

## 12. Where things live

- Backend: `Backend/app/`
- Services: `Services/embeddings/`, `Services/kg_driver/`
- Contracts: `Contracts/`
- Tests: `Tests/`

---

If you want, I can now:
- generate SQL to create a dedicated `iris_user` and update `Backend/app/.env` (with your permission), or
- remove `query_vector` from API responses, or
- prepare a `pgvector` migration plan.

Tell me which follow-up you'd like and I'll implement it.

# IRIS