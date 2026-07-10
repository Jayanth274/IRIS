---
trigger: always_on
---

# Project Rules — IRIS (Industrial Risk Intelligence System)

## Architecture
- Retrieval pipeline order is fixed: taxonomy routing → Neo4j structured KG filter → ChromaDB embedding similarity ranking. Never collapse into plain semantic search over everything.
- Three-agent system (Safety, Compliance, Maintenance) coordinated by an orchestrator; merge order is Safety → Compliance → Maintenance.
- Never restructure the monorepo layout (backend/, services/, contracts/, infrastructure/, mocks/, tests/, docs/, frontend/) without asking first.
- Contracts (contracts/) are the source of truth — no implementation code before a schema is agreed.

## Tech Stack
- Locked stack only: PyMuPDF, pytesseract+pdf2image, Pydantic v2, spaCy, Claude API (claude-sonnet-4-6), Neo4j Community Edition via Neo4j Desktop (local — NOT Docker, NOT AuraDB), ChromaDB (embedded/persistent local client — NOT Docker), sentence-transformers (all-MiniLM-L6-v2), LangGraph (NOT CrewAI), FastAPI+uvicorn, python-dotenv, React+Vite.
- Do not add new dependencies without asking first.
- Do not suggest CrewAI, Apache Tika, Neo4j AuraDB, FAISS, or Docker — all already tried and rejected on this project.

## Behavior
- Always work in Planning mode — present a plan and wait for confirmation before executing multi-step or destructive actions.
- One step/feature at a time — never dump multiple steps, files, or commands in a single turn unless explicitly asked.
- Ask before running any command that installs, deletes, or modifies files outside current task scope.
- Never assume ambiguous requirements — ask first.

## Code Standards
- All Pydantic models use v2 syntax (model_config, field_validator — not v1 Config/validator).
- Every function/class has a docstring.
- Confidence scores are float 0.0–1.0 and must always carry an explicit band label (no_match / candidate / strong_match) — never used as a raw number without banding logic.
- No hardcoded secrets — always via .env / python-dotenv.

## Project-Specific Rules
- Human-in-the-loop at every confidence band, including "strong match" (0.85–1.0) — nothing is ever auto-applied.
- Compliance rules are extracted into the 6-field schema (equipment_type, location_context, rule_type, value, unit, comparison) — never stored/reasoned about as raw text.
- Every resolved case is written back into the knowledge graph automatically — core to the retiring-engineer knowledge-loss problem, not an optional optimization.
- Entity extraction targets domain-specific structured facts (equipment, failure modes, compliance fields) — not generic person/org/location NER.
- Frame the system's purpose as decision-support, not decision-making, in code comments/docs/explanations.