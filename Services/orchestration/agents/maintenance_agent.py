"""
maintenance_agent.py
Assesses the mechanical/operational side of a reported issue — likely
failure mode, recommended fix, urgency from a wear-and-tear (not danger)
perspective. Routed to for effectively every equipment type per the
taxonomy (Section 1) — this is the baseline agent almost every issue hits.

Ordered THIRD/last in the merged report (Step 6) — least time-sensitive
per the architecture doc's ordering logic.
"""

from dataclasses import dataclass
from typing import List, Optional


@dataclass
class MaintenanceFinding:
    likely_failure_mode: str
    recommended_action: str
    urgency: str                      # "routine" | "scheduled" | "urgent"
    similar_case_ids: List[str]
    reasoning: str


# Mirrors the "Common Failure Modes" column of the Equipment Taxonomy
# (architecture doc Section 1) — used as a fallback when no similar past
# case is found, so the agent can still say SOMETHING useful.
DEFAULT_FAILURE_MODES = {
    "centrifugal pump": "bearing wear, mechanical seal leak, cavitation, shaft misalignment",
    "compressor": "valve failure, seal/gasket leakage, excessive vibration, overheating, surge",
    "storage tank": "leak/hole, corrosion, unexplained level drop",
    "pressure vessel": "corrosion, overpressure, weld defect, fatigue crack",
    "furnace": "tube failure, flame instability, refractory damage",
    "electrical switchgear": "insulation breakdown, overheating, arc fault",
    "gas detector": "calibration drift, sensor failure, false reading",
    "piping": "corrosion, erosion, joint/flange leak",
    "hot work equipment": "permit violation, proximity to flammable atmosphere",
}


def run_maintenance_agent(
    issue_description: str,
    equipment_type: str,
    similar_cases: Optional[List[dict]] = None,
) -> MaintenanceFinding:
    """
    Main entry point, called by orchestration when the taxonomy gate
    routes an issue to Maintenance. Prefers grounding its recommendation
    in similar_cases (Step 3-4 output) over the generic taxonomy fallback,
    since a real past resolution is more useful than a category guess —
    this is the "system grows instead of staying static" principle
    (architecture doc Step 8) actually paying off in a live recommendation.
    """
    similar_cases = similar_cases or []

    if similar_cases:
        top_match = similar_cases[0]
        finding = _build_from_similar_case(top_match, equipment_type)
    else:
        finding = _build_from_taxonomy_fallback(issue_description, equipment_type)

    return finding


def _build_from_similar_case(top_match: dict, equipment_type: str) -> MaintenanceFinding:
    similarity = top_match.get("similarity", 0)
    resolution = top_match.get("metadata", {}).get("resolution", "See linked past case for resolution details.")

    urgency = "urgent" if similarity >= 0.85 else "scheduled"

    return MaintenanceFinding(
        likely_failure_mode=top_match.get("metadata", {}).get("failure_mode", "unspecified — see similar case"),
        recommended_action=resolution,
        urgency=urgency,
        similar_case_ids=[c.get("record_id", "") for c in [top_match]],
        reasoning=(
            f"Matched a similar past case at {similarity:.2f} similarity "
            f"for {equipment_type} — recommendation grounded in prior resolution."
        ),
    )


def _build_from_taxonomy_fallback(issue_description: str, equipment_type: str) -> MaintenanceFinding:
    likely_modes = DEFAULT_FAILURE_MODES.get(equipment_type, "unspecified failure mode")

    return MaintenanceFinding(
        likely_failure_mode=likely_modes,
        recommended_action=(
            f"No closely matching past case found. Recommend standard diagnostic "
            f"inspection for {equipment_type} covering: {likely_modes}."
        ),
        urgency="routine",
        similar_case_ids=[],
        reasoning=(
            f"No similar past cases matched above threshold — this may be a new "
            f"failure pattern for {equipment_type}. Logging this case (Step 8) will "
            f"help the next similar issue get a grounded match."
        ),
    )


if __name__ == "__main__":
    finding = run_maintenance_agent(
        issue_description="Unusual vibration on Pump-04",
        equipment_type="centrifugal pump",
        similar_cases=[],
    )
    print(finding)