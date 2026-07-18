"""
Glue layer: ties routes to kg_driver + embeddings.
Routes stay thin; logic lives here.
"""

from Services.embeddings.embedder import embed
from Services.embeddings.similarity import rank_candidates
from Services.kg_driver.models import CaseRecord
from Services.kg_driver.queries import filter_cases
from Services.kg_driver.write_back import write_case


def handle_new_case(equipment_type: str, failure_mode: str, description: str) -> dict:
    """
    Steps 3 + 4: filter by structured fields, then rank by similarity.
    """
    query_vector = embed(description)

    candidates = filter_cases(equipment_type, failure_mode)
    candidate_dicts = [
        {
            "case_id": c.case_id,
            "vector": c.embedding_vector,
            "description": c.description,
            "resolution": c.resolution,
        }
        for c in candidates
        if c.embedding_vector
    ]

    ranked = rank_candidates(query_vector, candidate_dicts)

    return {
        "query_vector": query_vector,
        "matches": ranked,
    }


def handle_decision(
    case_id: str,
    equipment_type: str,
    failure_mode: str,
    description: str,
    resolution: str,
) -> bool:
    """
    Step 8: after human decision, log the case + resolution back to KG.
    """
    vector = embed(description)
    case = CaseRecord(
        case_id=case_id,
        equipment_type=equipment_type,
        failure_mode=failure_mode,
        description=description,
        resolution=resolution,
        embedding_vector=vector,
    )
    return write_case(case)
