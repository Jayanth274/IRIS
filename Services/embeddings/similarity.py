from typing import List, Dict, Any
import numpy as np
from Services.embeddings.config import NO_MATCH_THRESHOLD, STRONG_MATCH_THRESHOLD


def score(vector_a: List[float], vector_b: List[float]) -> float:
    a = np.array(vector_a, dtype=float)
    b = np.array(vector_b, dtype=float)
    denom = np.linalg.norm(a) * np.linalg.norm(b)
    if denom == 0:
        return 0.0
    return float(np.dot(a, b) / denom)


def _confidence_band(s: float) -> str:
    if s < NO_MATCH_THRESHOLD:
        return "no_match"
    if s < STRONG_MATCH_THRESHOLD:
        return "candidate"
    return "strong_match"


def rank_candidates(query_vector: List[float], candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    scored = []
    q = np.array(query_vector, dtype=float)
    for c in candidates:
        v = np.array(c["vector"], dtype=float)
        s = score(q, v)
        # squared L2 distance as tie-breaker
        dist = float(np.sum((q - v) ** 2))
        entry = dict(c)
        entry["similarity_score"] = s
        entry["confidence_band"] = _confidence_band(s)
        entry["_distance"] = dist
        scored.append(entry)

    # sort by similarity desc, then distance asc
    scored.sort(key=lambda x: (-x["similarity_score"], x["_distance"]))
    for e in scored:
        e.pop("_distance", None)
    return scored
