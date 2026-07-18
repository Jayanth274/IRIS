"""
safety_agent.py
Assesses immediate danger for a reported issue. Runs whenever the
Categorization Gate (routing/taxonomy_gate.py) routes an issue here —
per architecture doc Section 1, that's any equipment where failure could
cause fire/explosion/injury (Compressor, Storage Tank, Pressure Vessel,
Furnace, Electrical Switchgear, Piping, Hot Work Equipment).

Ordered FIRST in the merged report (Step 6) — the doc is explicit that
this is because live danger can exist before any rule has caught up to
it (Visakhapatnam: compliant on paper, dangerous in practice).
"""

from dataclasses import dataclass
from typing import List, Optional
from enum import Enum


class SeverityLevel(str, Enum):
    CRITICAL = "critical"   # immediate danger, stop work / evacuate
    HIGH = "high"           # urgent, act within hours
    MODERATE = "moderate"   # monitor closely, act within days
    LOW = "low"             # no immediate danger, log and move on


@dataclass
class SafetyFinding:
    severity: SeverityLevel
    hazard_type: str            # e.g. "fire risk", "toxic release", "explosion risk"
    reasoning: str               # why this severity — shown to the human reviewer (Step 7)
    similar_incident_ids: List[str]  # traceability to matched past cases
    immediate_action_required: bool


# Failure modes that map to elevated severity by default — mirrors the
# "could cause fire/explosion/injury if missed -> add Safety" routing
# logic in the architecture doc's Equipment Taxonomy section.
HIGH_RISK_KEYWORDS = {
    "leak": SeverityLevel.HIGH,
    "gas": SeverityLevel.CRITICAL,
    "overpressure": SeverityLevel.CRITICAL,
    "flame instability": SeverityLevel.CRITICAL,
    "arc fault": SeverityLevel.HIGH,
    "crack": SeverityLevel.HIGH,
    "corrosion": SeverityLevel.MODERATE,
    "vibration": SeverityLevel.MODERATE,
}


def assess_severity(issue_description: str, equipment_type: str) -> SeverityLevel:
    """
    Keyword-based severity scoring for the hackathon MVP. Deliberately
    simple and explainable — a judge can see exactly why an issue was
    flagged CRITICAL, which matters more for a decision-support demo
    than a black-box ML classifier would.
    """
    text_lower = issue_description.lower()
    matched_levels = [
        level for keyword, level in HIGH_RISK_KEYWORDS.items()
        if keyword in text_lower
    ]

    if not matched_levels:
        return SeverityLevel.LOW

    # Take the worst-case match — safety errs toward caution, never
    # averages risk down
    severity_order = [SeverityLevel.CRITICAL, SeverityLevel.HIGH,
                       SeverityLevel.MODERATE, SeverityLevel.LOW]
    for level in severity_order:
        if level in matched_levels:
            return level
    return SeverityLevel.LOW


def run_safety_agent(
    issue_description: str,
    equipment_type: str,
    similar_cases: Optional[List[dict]] = None,
) -> SafetyFinding:
    """
    Main entry point, called by orchestration/main.py (or merge/report_merger.py)
    when the taxonomy gate routes an issue to Safety.

    similar_cases comes from vector_store_client.query() — past incidents
    with the same equipment_type, ranked by similarity (Steps 3-4). Used
    here to cite precedent in the reasoning, not to override the current
    assessment.
    """
    similar_cases = similar_cases or []
    severity = assess_severity(issue_description, equipment_type)

    hazard_type = _infer_hazard_type(issue_description)
    reasoning = _build_reasoning(severity, hazard_type, equipment_type, similar_cases)

    return SafetyFinding(
        severity=severity,
        hazard_type=hazard_type,
        reasoning=reasoning,
        similar_incident_ids=[c.get("record_id", "") for c in similar_cases[:3]],
        immediate_action_required=severity in (SeverityLevel.CRITICAL, SeverityLevel.HIGH),
    )


def _infer_hazard_type(issue_description: str) -> str:
    text_lower = issue_description.lower()
    if "gas" in text_lower or "toxic" in text_lower:
        return "toxic release risk"
    if "fire" in text_lower or "flame" in text_lower or "overheat" in text_lower:
        return "fire risk"
    if "pressure" in text_lower or "explosion" in text_lower:
        return "explosion risk"
    if "arc" in text_lower or "electrical" in text_lower:
        return "electrical hazard"
    return "general mechanical hazard"


def _build_reasoning(
    severity: SeverityLevel,
    hazard_type: str,
    equipment_type: str,
    similar_cases: List[dict],
) -> str:
    base = f"Flagged {severity.value.upper()} — {hazard_type} on {equipment_type}."
    if similar_cases:
        base += f" {len(similar_cases)} similar past case(s) found for reference."
    else:
        base += " No closely matching past cases — treat as a new pattern."
    return base


if __name__ == "__main__":
    finding = run_safety_agent(
        issue_description="Gas leak detected near Compressor K-01, strong smell reported.",
        equipment_type="compressor",
    )
    print(finding)