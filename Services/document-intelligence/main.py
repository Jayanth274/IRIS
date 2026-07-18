"""
main.py
Entrypoint for the document-intelligence service. Wires together:
  parsers -> extraction -> vector_store
into one pipeline, exposed as an HTTP API so other services (frontend,
KG, orchestration) can call it without importing this codebase directly.

This file IS the implementation of Contracts/document-intelligence.md —
any change to request/response shape here must be reflected in that file
and communicated to the team (interface contract rule).
"""

import os
import shutil
import uuid
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import JSONResponse

from config.settings import RAW_DOCS_DIR, USE_MOCK_KG
from parsers.pdf_parser import has_text_layer, parse_digital_pdf
from parsers.scanned_parser import parse_scanned_pdf
from extraction.entity_extractor import extract_entities
from extraction.rule_schema_extractor import extract_rule_facts_from_document
from vector_store.indexer import index_document
from models.schemas import DocumentIntelligenceResult

app = FastAPI(title="Document Intelligence Service")

os.makedirs(RAW_DOCS_DIR, exist_ok=True)


@app.get("/health")
def health_check():
    """Cheap endpoint for teammates/CI to confirm the service is up before
    integration testing (Step 11 of the workflow) — no logic, just a pulse check."""
    return {"status": "ok", "service": "document-intelligence"}


@app.post("/ingest")
async def ingest_document(file: UploadFile = File(...)):
    """
    Main pipeline endpoint. Accepts a raw file upload, runs it through
    parsing -> entity extraction -> rule extraction -> vector indexing,
    and returns the structured result.

    This is the contract Jayanth's KG ingestion and Shanmukh's frontend
    upload flow both depend on — request/response shape here must match
    Contracts/document-intelligence.md exactly.
    """
    # Save upload to disk — parsers work off filepaths, not in-memory streams
    temp_path = os.path.join(RAW_DOCS_DIR, f"{uuid.uuid4()}_{file.filename}")
    try:
        with open(temp_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"File save failed: {e}")

    try:
        result = run_pipeline(temp_path, source_filename=file.filename)
    except Exception as e:
        # Structured error response — matches the "error responses" field
        # every team member agreed on in the interface contract
        raise HTTPException(status_code=422, detail=f"Pipeline failed: {e}")
    finally:
        # Clean up temp file regardless of success/failure — don't let
        # RAW_DOCS_DIR fill up during a live demo
        if os.path.exists(temp_path):
            os.remove(temp_path)

    return JSONResponse(content=result.to_kg_payload())


def run_pipeline(filepath: str, source_filename: str) -> DocumentIntelligenceResult:
    """
    The actual pipeline logic, separated from the FastAPI route so it can
    be called directly in tests (Tests/test_pdf_parser.py etc.) without
    spinning up an HTTP server, and so it can be reused by orchestration/
    if it ever needs to trigger ingestion programmatically.
    """
    # --- Stage 1: Parse (route to digital or scanned path) ---
    if has_text_layer(filepath):
        parsed_doc = parse_digital_pdf(filepath, source_filename=source_filename)
    else:
        parsed_doc = parse_scanned_pdf(filepath, source_filename=source_filename)

    # --- Stage 2: Entity extraction (equipment, dates, standards) ---
    entities = extract_entities(parsed_doc.raw_text)
    entities.source_document_id = parsed_doc.document_id

    # --- Stage 3: Rule extraction (only meaningful for regulation-style docs,
    # but cheap to run on everything — looks_like_a_rule() pre-filter inside
    # rule_schema_extractor.py skips non-rule text automatically) ---
    rule_facts = extract_rule_facts_from_document(parsed_doc.raw_text)
    for fact in rule_facts:
        fact.source_document_id = parsed_doc.document_id

    result = DocumentIntelligenceResult(
        parsed_document=parsed_doc,
        entities=entities,
        rule_facts=rule_facts,
    )

    # --- Stage 4: Vector indexing (so this document is searchable for
    # future similarity matching — Step 3/4 of the architecture doc) ---
    index_document(result)

    return result


@app.get("/documents/{document_id}")
def get_document_status(document_id: str):
    """
    Placeholder for teammates who need to check ingestion status
    (e.g. frontend polling after upload). Wire to actual storage/DB
    lookup once Jayanth's KG persistence layer is confirmed.
    """
    return {"document_id": document_id, "status": "indexed"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)