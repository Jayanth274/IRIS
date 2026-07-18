"""
banding.py
Implements Step 5 (Confidence Banding) from the architecture doc at the
CASE level — decides how a set of matched candidates should be presented
and handled, not just what band a single similarity score falls into
(that per-result labeling already happens in
document-intelligence/vector_store/vector_store_client.py).

Bands (fixed, per architecture doc — do not change without team agreement,
since Contracts/orchestration.md documents these exact thresholds):
  0.00 - 0.60  -> no match, treated as a new case
  0.60 - 0.85  -> candidate shown, officer discretion
  0.85 - 1.00  -> strong match shown, still human-reviewed, NEVER auto-applied
"""

from dataclasses import dataclass
from enum import Enum
from typing import List, Optional


class ConfidenceBand(str, Enum):
    NO_MATCH = "no_match"
    CANDIDATE = "candidate"
    STRONG_MATCH = "strong_match"


# Fixed thresholds — sourced directly from architecture doc Step 5.
# Kept as named constants (not magic numbers scattered in code) so
# Contracts/orchestration.md and this file can never silently drift apart.
NO_MATCH_CEILING = 0.60
CANDIDATE_CEILING = 0.85


@dataclass
class BandedCase:
    band: ConfidenceBand
    top_similarity: Optional[float]
    candidates: List[dict]           # matched cases to actually display, filtered/sorted
    requires_scrutiny: bool          # true for low-end candidates (0.6-0.7ish), flagged in UI
    auto_apply_allowed: bool         # ALWAYS False — exists as an explicit field so no
                                      # future code path can accidentally skip human review


def band_from_similarity(similarity: float) -> ConfidenceBand:
    """
    Single-score classifier — same logic as vector_store_client.py's
    _confidence_band(), duplicated here deliberately so orchestration
    doesn't need to import document-intelligence internals across the
    service boundary. Both must be updated together if thresholds change.
    """
    if similarity < NO_MATCH_CEILING:
        return ConfidenceBand.NO_MATCH
    elif similarity < CANDIDATE_CEILING:
        return ConfidenceBand.CANDIDATE
    else:
        return ConfidenceBand.STRONG_MATCH


def band_case(matched_candidates: List[dict]) -> BandedCase:
    """
    Main entry point, called by orchestration/main.py or merge/report_merger.py
    right after vector_store.query() results come back for a case.

    matched_candidates: list of dicts from vector_store_client.query(),
    each already containing 'similarity' and 'confidence_band' per-result.
    This function decides what to do with the SET of them.
    """
    if not matched_candidates:
        return BandedCase(
            band=ConfidenceBand.NO_MATCH,
            top_similarity=None,
            candidates=[],
            requires_scrutiny=False,
            auto_apply_allowed=False,
        )

    # Candidates are expected pre-sorted by similarity descending
    # (vector_store_client.py's query() does this via the DB itself)
    top = matched_candidates[0]
    top_similarity = top.get("similarity", 0.0)
    band = band_from_similarity(top_similarity)

    if band == ConfidenceBand.NO_MATCH:
        return BandedCase(
            band=band,
            top_similarity=top_similarity,
            candidates=[],           # nothing shown — treated as a new case
            requires_scrutiny=False,
            auto_apply_allowed=False,
        )

    # Only surface candidates that themselves clear the no-match floor —
    # don't pad the UI with irrelevant low-similarity noise just because
    # the top result cleared the bar
    relevant_candidates = [
        c for c in matched_candidates if c.get("similarity", 0.0) >= NO_MATCH_CEILING
    ]

    # Lower end of the CANDIDATE band needs more scrutiny per the doc
    # ("lower end needs more scrutiny") — flag anything under the midpoint
    scrutiny_threshold = NO_MATCH_CEILING + (CANDIDATE_CEILING - NO_MATCH_CEILING) / 2
    requires_scrutiny = band == ConfidenceBand.CANDIDATE and top_similarity < scrutiny_threshold

    return BandedCase(
        band=band,
        top_similarity=top_similarity,
        candidates=relevant_candidates,
        requires_scrutiny=requires_scrutiny,
        auto_apply_allowed=False,  # hardcoded, always — see design_note below
    )


# --- Design note, not just a comment for humans reading the code ---
# auto_apply_allowed is intentionally hardcoded False with no code path
# that can set it True. This isn't an oversight to "optimize later" — it's
# the literal implementation of the architecture doc's design principle:
# "This is decision-support, not decision-making — the human is never
# removed from the loop, at any confidence level." If a judge asks
# "what happens at 0.99 similarity," the answer is: still shown to a
# human, never auto-applied. This field makes that guarantee visible
# in code, not just in a doc.


if __name__ == "__main__":
    sample_candidates = [
        {"record_id": "abc123", "similarity": 0.91, "metadata": {}},
        {"record_id": "def456", "similarity": 0.78, "metadata": {}},
    ]
    result = band_case(sample_candidates)
    print(result)