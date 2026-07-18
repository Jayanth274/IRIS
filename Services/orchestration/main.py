"""
main.py
Entrypoint for the orchestration service. Wires together:
  taxonomy_gate (Step 2) -> document-intelligence /search (Step 3-4) ->
  banding (Step 5) -> agents (Step 6) -> report_merger (Step 6)
into one API endpoint. This is the implementation of Contracts/orchestration.md.

Calls document-intelligence over HTTP (not direct import) — the two
services are decoupled per the monorepo interface-contract rule, and this
also means orchestration can run against MOCK document-intelligence
responses while that service is still being built.
"""

import os
import requests
from datetime import datetime
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Optional

from routing.taxonomy_gate import route_issue
from merge.report_merger import merge_report

app = FastAPI(title="Orchestration Service")

DOCUMENT_INTELLIGENCE_URL = os.getenv(
    "DOCUMENT_INTELLIGENCE_URL", "http://localhost:8000"
)
USE_MOCK_DOC_INTELLIGENCE = os.getenv("USE_MOCK_DOC_INTELLIGENCE", "true").lower() == "true"

# KG service (Jayanth) — used to fetch RuleFacts for the compliance agent
KG_SERVICE_URL = os.getenv("KG_SERVICE_URL", "http://localhost:8003")
USE_MOCK_KG = os.getenv("USE_MOCK_KG", "true").lower() == "true"


class IssueReportRequest(BaseModel):
    """Request shape — matches Contracts/orchestration.md. Frontend
    (Shanmukh) submits exactly this after a technician logs a new issue (Step 1)."""
    case_id: str
    equipment_type: str
    equipment_id: Optional[str] = None
    issue_description: str


@app.get("/health")
def health_check():
    return {"status": "ok", "service": "orchestration"}


@app.post("/process-issue")
def process_issue(request: IssueReportRequest):
    """
    Main pipeline endpoint. Takes a raw issue report (Step 1) and runs
    the full Steps 2-6 pipeline, returning one merged report ready for
    human review (Step 7).
    """
    try:
        # --- Step 2: Categorization Gate ---
        routing_decision = route_issue(
            equipment_type=request.equipment_type,
            issue_description=request.issue_description,
        )

        # --- Step 3-4: Structured Filter + Similarity Ranking
        # (delegated to document-intelligence's vector store) ---
        similar_cases = fetch_similar_cases(
            query_text=request.issue_description,
            equipment_type=request.equipment_type,
        )

        # --- Fetch applicable RuleFacts for the compliance agent, if routed ---
        matched_rule_facts = []
        if "compliance" in routing_decision.routed_agents:
            matched_rule_facts = fetch_rule_facts(request.equipment_type)

        # --- Step 5-6: Banding + Agents + Merge (all inside merge_report) ---
        report = merge_report(
            case_id=request.case_id,
            equipment_type=request.equipment_type,
            issue_description=request.issue_description,
            routed_agents=routing_decision.routed_agents,
            similar_cases=similar_cases,
            matched_rule_facts=matched_rule_facts,
        )

        result = report.to_dict()
        result["routing_reasoning"] = routing_decision.reasoning  # useful for demo/debug UI

        return JSONResponse(content=result)

    except Exception as e:
        raise HTTPException(status_code=422, detail=f"Orchestration pipeline failed: {e}")


def fetch_similar_cases(query_text: str, equipment_type: str) -> list:
    """
    Calls document-intelligence's vector search endpoint. Falls back to
    a mock response when USE_MOCK_DOC_INTELLIGENCE=True, so orchestration
    can be built/demoed before that service's search endpoint is ready —
    per the workflow's 'develop independently with mock data' rule.
    """
    if USE_MOCK_DOC_INTELLIGENCE:
        return _mock_similar_cases()

    try:
        response = requests.post(
            f"{DOCUMENT_INTELLIGENCE_URL}/search",
            json={"query_text": query_text, "equipment_type": equipment_type, "top_k": 5},
            timeout=10,
        )
        response.raise_for_status()
        return response.json().get("results", [])
    except requests.RequestException as e:
        # Don't fail the whole pipeline just because similarity search is
        # down — degrade to "no similar cases found" and let the agents
        # still run on taxonomy fallback logic (maintenance_agent already
        # handles empty similar_cases gracefully)
        print(f"WARNING: document-intelligence search failed: {e}")
        return []


def fetch_rule_facts(equipment_type: str) -> list:
    """
    Calls Jayanth's KG service for applicable RuleFacts. Same mock-fallback
    pattern as above — compliance_agent already handles an empty list
    gracefully (returns 'no applicable rules found').
    """
    if USE_MOCK_KG:
        return _mock_rule_facts(equipment_type)

    try:
        response = requests.get(
            f"{KG_SERVICE_URL}/rules",
            params={"equipment_type": equipment_type},
            timeout=10,
        )
        response.raise_for_status()
        return response.json().get("rules", [])
    except requests.RequestException as e:
        print(f"WARNING: KG rule fetch failed: {e}")
        return []



import json
from pathlib import Path

MOCKS_DIR = Path(__file__).resolve().parents[2] / "Mocks"  # adjust depth to your actual folder nesting


def _mock_similar_cases() -> list:
    with open(MOCKS_DIR / "mock_vector_search_results.json") as f:
        return json.load(f)["results"]


def _mock_rule_facts(equipment_type: str) -> list:
    with open(MOCKS_DIR / "mock_kg_rule_facts.json") as f:
        all_mocks = json.load(f)
    return all_mocks.get(equipment_type.lower(), [])


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8004)