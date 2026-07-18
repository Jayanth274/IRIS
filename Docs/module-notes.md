# Document Intelligence & Orchestration — Module Notes
Owner: Pranai
Covers: Services/document-intelligence, Services/orchestration

---

## Why two services, not one

document-intelligence and orchestration are split because they're genuinely
different pipeline stages with different consumers:

- document-intelligence: parsing -> extraction -> vector store.
  Consumed by: KG ingestion (Jayanth), frontend uploads (Shanmukh).
- orchestration: routing -> agents -> merge.
  Consumed by: frontend issue-report screen (Shanmukh), reads from
  document-intelligence's vector store + Jayanth's KG.

Jayanth's KG/validation layer sits BETWEEN these two services. Keeping them
separate lets each be built, tested, and demoed independently — you don't
need orchestration working to demo document ingestion, or vice versa.

They talk to each other over HTTP (not direct Python imports), same as
they'll talk to Jayanth's and Mohiddin's services. This was a deliberate
choice to keep the monorepo's module boundaries real, not just folders —
per the team's "communicate through agreed interfaces" rule.

---

## Why mocks are everywhere (USE_MOCK_KG, USE_MOCK_EMBEDDINGS, USE_MOCK_DOC_INTELLIGENCE)

Three teammates' services (embeddings, KG, vector search) were being built
in parallel with mine. Every external call in my code has a mock fallback
so I could build and test end-to-end without waiting on anyone. Flip each
flag independently in `.env` as each teammate's real service comes online —
they don't all need to flip at once.

All external calls fail SOFT, not hard (see fetch_similar_cases,
fetch_rule_facts in orchestration/main.py) — if a teammate's service is
down mid-hackathon, orchestration degrades to "no similar cases found"
rather than crashing the whole demo.

---

## Key design decisions worth explaining to judges

**1. Structured filter before similarity ranking (Steps 3-4)**
vector_store_client.query()'s `where` clause filters by equipment_type
FIRST, then ranks by embedding similarity only within that filtered set.
This is deliberate — NOT plain semantic search over the whole corpus,
which is what every other RAG demo does. Implements the design principle
directly, not just in spirit.

**2. Confidence bands are hardcoded constants (0.6 / 0.85), not tunable**
Kept as named constants (NO_MATCH_CEILING, CANDIDATE_CEILING) in
orchestration/confidence/banding.py so they can't silently drift from
what's documented. Any change to these numbers must be a deliberate,
communicated change across the team, not a quiet tweak in one file.

**3. auto_apply_allowed and requires_human_review are hardcoded, twice**
banding.py's `auto_apply_allowed` and report_merger.py's
`requires_human_review` are both hardcoded to their safe value with no
code path that can flip them. This is intentional double-coverage of the
same guarantee at two different layers (similarity matching, and the
final report) — "decision-support, not decision-making" isn't just a
sentence in the architecture doc, it's enforced in code, twice over.

**4. Routing (taxonomy_gate.py) is additive-only**
Text-signal keyword escalation (e.g. "gas leak" mentioned in a pump issue)
can only ADD agents beyond the equipment's taxonomy default — it can never
REMOVE an agent the taxonomy already requires. Safety-first by
construction: the taxonomy table is a floor, not a ceiling.

**5. Unknown equipment types default to Maintenance, not an error**
A hackathon demo shouldn't crash on an unrecognized equipment string.
Graceful degradation to the safest reasonable default > a 500 error in
front of judges.

**6. Rule extraction pre-filters before calling the LLM**
rule_schema_extractor.py's looks_like_a_rule() skips non-rule sentences
(preambles, definitions) before spending an API call on them — only
candidate sentences with trigger words ("shall", "at least", etc.) go to
Claude. Keeps regulation-document ingestion fast and cheap.

**7. Two confidence-banding implementations exist, deliberately**
vector_store_client.py's `_confidence_band()` labels a SINGLE similarity
score (per-result metadata). orchestration/confidence/banding.py's
`band_case()` decides what to do with the WHOLE SET of matches for a case
(what to show, whether to flag for scrutiny). Not duplication — different
jobs, different layers.

---

## Known gaps / things to revisit before final demo

- Entity extraction (entity_extractor.py) uses regex/pattern matching only,
  no LLM fallback yet — works for clean equipment IDs but may miss
  free-text location_context. Add if time allows.
- location_context in ExtractedEntities is currently always null from
  entity_extractor.py — needs an LLM pass or better regex to fill in.
- Compliance agent's continuous check (run_continuous_check in
  compliance_agent.py) is implemented but not yet wired to an ingestion
  trigger anywhere — needs a call site once Jayanth's KG ingestion flow
  is confirmed.
- No auth/rate-limiting on either service's endpoints — fine for a
  hackathon demo, flag if this ever needs to be real.
- Chunking in indexer.py is naive fixed-size (500 chars, 50 overlap) —
  not sentence-aware. Could split mid-sentence on long documents. Works
  for demo scale, revisit if real documents cause bad matches.

---

## Environment variables this module needs

See config/settings.py for full list. Minimum to run locally:

DOCUMENT_INTELLIGENCE_URL=http://localhost:8000
KG_SERVICE_URL=http://localhost:8003
USE_MOCK_KG=true
USE_MOCK_EMBEDDINGS=true
USE_MOCK_DOC_INTELLIGENCE=true
EMBEDDINGS_SERVICE_URL=http://localhost:8002/embed
VECTOR_STORE_URL=./data/vector_store
ANTHROPIC_API_KEY=<your key, for rule_schema_extractor.py>

Windows-specific (see .env.example):
TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe
POPPLER_PATH=C:\poppler\poppler-24.xx.x\Library\bin

---

## How to run both services locally

# document-intelligence (port 8000)
cd Services/document-intelligence
python main.py

# orchestration (port 8004)
cd Services/orchestration
python main.py

# tests
pytest Tests/ -v