# IRIS Backend — Overview for Teammates

This document summarizes the Backend, Embeddings, and KG Driver components you own, how they connect, the runtime stack, useful commands, tests, and outstanding action items for Frontend, Integration, and ML teammates.

## 1. High-level architecture
- Backend (FastAPI): exposes HTTP endpoints for case submission and decision logging.
- Embeddings service: uses `sentence-transformers` (`all-MiniLM-L6-v2`) to produce 384-dim vectors.
- KG Driver (Postgres): stores case records in `cases` table and provides structured filtering and upsert write-back.

Flow (Step numbers refer to project flow):
1. Frontend POSTs a case to `POST /cases` (structured fields + description).
2. Backend controller filters `cases` by `equipment_type` & `failure_mode` (structured filter).
3. Backend computes an embedding for the incoming description (embedding service).
4. Backend ranks candidate cases with cosine similarity and assigns a `confidence_band`.
5. Frontend displays `matches` to users.
6. When a user makes a decision, Frontend POSTs to `POST /cases/{case_id}/decision`.
7. Backend computes embedding for the decision description and writes (UPSERT) a `CaseRecord` back to Postgres.

## 2. Stack & key dependencies
- Language: Python 3.12
- Web: FastAPI + Uvicorn
- DB: PostgreSQL 13.x (no Docker; running locally)
- DB driver: `psycopg2-binary` (connection pooling via `SimpleConnectionPool`)
- Embeddings: `sentence-transformers` (Hugging Face model `all-MiniLM-L6-v2`)
- Env loader: `python-dotenv`
- Testing: `pytest`

Install project deps (Backend):
```
py -3.12 -m pip install -r Backend/app/requirements.txt
```

## 3. Files you (Mohiddin) own (important)
- Backend/app/
  - `main.py` — app factory and router registration; `load_dotenv()` at the top
  - `routes/case_routes.py` — HTTP routes (thin; delegates to controller)
  - `routes/health.py` — `GET /health`
  - `controllers/case_controller.py` — business logic (filter → embed → rank; decision write-back)
  - `middleware/error_handler.py` — global JSON error shape
  - `requirements.txt` — backend dependencies (includes `python-dotenv`)
  - `scripts/test_api_calls.py` — small helper to exercise endpoints
  - `scripts/check_db_connection.py` (project root `scripts/`) — DB sanity check

- Services/embeddings/
  - `config.py` — model name, VECTOR_DIM, thresholds
  - `embedder.py` — `embed(text: str) -> list[float]` (lazy-loads model; validates input)
  - `similarity.py` — `score()`, `_confidence_band()`, `rank_candidates()`

- Services/kg_driver/
  - `connection.py` — connection pool and helpers (`get_connection`, `release_connection`)
  - `models.py` — `CaseRecord` dataclass
  - `queries.py` — `filter_cases(equipment_type, failure_mode)` → List[CaseRecord]
  - `write_back.py` — `write_case(case: CaseRecord) -> bool` (INSERT ... ON CONFLICT DO UPDATE)
  - `schema.sql` — DB schema; `embedding_vector` implemented as `FLOAT8[]` (pgvector commented out)

- Contracts/
  - `api_contracts.md` — frozen API contract front-end and orchestrator will use
  - `kg_driver_interface.md`, `embeddings_interface.md` — interface contracts (unchanged)

## 4. Database schema (cases table)
- Table: `cases`
  - `case_id TEXT PRIMARY KEY`
  - `equipment_type TEXT NOT NULL`
  - `failure_mode TEXT NOT NULL`
  - `description TEXT NOT NULL`
  - `resolution TEXT`
  - `embedding_vector FLOAT8[]`  (stored as array of doubles)
  - `timestamp TIMESTAMP DEFAULT NOW()`

Index: `idx_equipment_failure` on `(equipment_type, failure_mode)` for fast structured filtering.

Note: `pgvector` is currently commented out in `schema.sql` because it is not installed locally. If you enable it, you can change `FLOAT8[]` → `VECTOR(384)` and use native vector indexes.

## 5. API (from `Contracts/api_contracts.md`) — exact shapes
- POST /cases
  - Request: `{ "equipment_type": str, "failure_mode": str, "description": str }`
  - Response 200: `{ "query_vector": [float,...], "matches": [ {"case_id": str, "similarity_score": float, "confidence_band": str, "description": str, "resolution": str } ] }`

- POST /cases/{case_id}/decision
  - Request: `{ "equipment_type": str, "failure_mode": str, "description": str, "resolution": str }`
  - Response 200: `{ "status": "logged", "case_id": str }`

- Error shape (all endpoints): `500 { "error": true, "message": str }`

Routes are intentionally thin; all business logic is in `controllers/case_controller.py`.

## 6. How embeddings are handled
- Model: `sentence-transformers/all-MiniLM-L6-v2` (384 dims).
- `embed(text)` validates non-empty text, lazy-loads the model (singleton) and returns a 384-d list of floats.
- `score(a,b)` computes cosine similarity (0–1); `_confidence_band()` maps to `no_match`/`candidate`/`strong_match` using thresholds in `config.py`.
- `rank_candidates(query_vector, candidates)` adds `similarity_score` and `confidence_band`, sorts by similarity (and by distance tiebreaker when needed).

Model download: first run will download weights from Hugging Face — requires internet access. You can set `HF_TOKEN` env var to increase rate limits.

## 7. How to run locally (developer quickstart)
1. Create/activate venv (you already have `C:\Users\mdmoh\IRIS\venv`).
2. Install dependencies:
   ```powershell
   py -3.12 -m pip install -r Backend/app/requirements.txt
   ```
3. Ensure Postgres is running and `Backend/app/.env` contains credentials:
   - `PG_HOST`, `PG_PORT`, `PG_DB`, `PG_USER`, `PG_PASSWORD`
4. Sanity-check DB connection:
   ```powershell
   py -3.12 scripts/check_db_connection.py
   # Expect: DB CONNECTION OK
   ```
5. Run tests locally:
   ```powershell
   py -3.12 -m pytest Tests/ -v
   ```
6. Start server (in a terminal with PG env vars set or `.env` loaded):
   ```powershell
   $Env:PG_PASSWORD='...'
   py -3.12 -m uvicorn Backend.app.main:app --reload
   ```

## 8. Tests and CI notes
- Unit & integration tests are under `Tests/`. They include:
  - `test_embeddings.py` / `test_embeddings_unit.py` — embedding service and ranking
  - `test_kg_driver.py` / `test_kg_driver_unit.py` — DB queries and write-back
- Tests pass locally (last run: all tests green).
- `test_kg_driver.py` cleans up inserted test rows to stay idempotent.

## 9. Troubleshooting tips
- If `psycopg2` raises `password authentication failed for user "postgres"`:
  - Ensure env vars in the shell match `Backend/app/.env` or export them before running the server.
  - To test: `psql -h $PG_HOST -U $PG_USER -d $PG_DB` and run `SELECT 1;`.
- If model download is slow or rate-limited:
  - Set `HF_TOKEN` env var (Hugging Face token) or run once and rely on the local cache.
- If you enable `pgvector`, update `schema.sql` and migrate `FLOAT8[]` → `VECTOR(384)`; I can prepare migration SQL.

## 10. Action items / decisions needed from Mohiddin
1. Create a dedicated DB user (recommended) — I can prepare SQL and update `Backend/app/.env` if you permit.
2. Decide whether to remove `query_vector` from API responses (privacy/payload). I left it in for debugging.
3. Decide if/when to enable `pgvector` and migrate the schema.
4. Confirm thresholds (`NO_MATCH_THRESHOLD`=0.6, `STRONG_MATCH_THRESHOLD`=0.85) are final.

## 11. Notes for teammates
- Frontend (Shanmukh):
  - Use `Contracts/api_contracts.md` for request/response shapes. Call `POST /cases` and present `matches`.
  - The `matches` list includes `case_id`, `similarity_score`, `confidence_band`, `description`, and `resolution`.
  - For decisions, POST to `POST /cases/{case_id}/decision` with the body specified in the contract.

- Integration (Pranai):
  - The backend exposes simple HTTP endpoints; orchestrator should POST to `/cases` and forward decisions to `/cases/{case_id}/decision`.
  - For runtime, ensure env vars for Postgres and HF_TOKEN (optional) are available to the process.

- ML / Model (Model Guy):
  - Embedding model: `all-MiniLM-L6-v2` (sentence-transformers). Vector dim = 384.
  - Current storage is `FLOAT8[]`. If you enable `pgvector`, I will migrate storage to `VECTOR(384)` and update queries.
  - If you want alternative models, update `Services/embeddings/config.py` and validate dimension and runtime performance.

## 12. Contact & next steps
- If you want me to (choose one):
  - Prepare SQL and create `iris_user` DB account and update `.env` (I will not change production credentials without your ok).
  - Remove `query_vector` from `/cases` responses.
  - Prepare `pgvector` migration SQL and steps.

---
This README lives at `Backend/app/README.md`. Tell me which next step I should take and I will implement it.
