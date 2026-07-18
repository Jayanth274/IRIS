"""
report_merger.py
Implements Step 6 of the architecture doc: Multi-Agent Response + Orchestration.
Calls whichever agents the taxonomy gate routed to, collects their findings,
merges in the banded similarity candidates, and orders the final report:
  1. Safety      — live danger, doesn't wait for paperwork
  2. Compliance   — real violations, rarely seconds-matter urgent
  3. Maintenance — least time-sensitive

This file owns ORDERING AND ASSEMBLY only — it does not decide severity,
compliance status, or recommended fixes; that logic lives in each agent.
"""

from dataclasses import dataclass, asdict
from typing import List, Optional
from datetime import datetime

from agents.safety_agent import run_safety_agent, SafetyFinding
from agents.compliance_agent import run_compliance_agent_on_issue, ComplianceFinding
from agents.maintenance_agent import run_maintenance_agent, MaintenanceFinding
from confidence.banding import band_case, BandedCase


# Fixed priority order — mirrors architecture doc Section "Step 6" exactly.
# Defined once, here, so no other file needs to re-decide agent ordering.
AGENT_PRIORITY_ORDER = ["safety", "compliance", "maintenance"]


@dataclass
class MergedReport:
    case_id: str
    equipment_type: str
    issue_description: str
    routed_agents: List[str]                      # which agents were triggered by Step 2
    safety_finding: Optional[SafetyFinding]
    compliance_finding: Optional[ComplianceFinding]
    maintenance_finding: Optional[MaintenanceFinding]
    banded_similarity: BandedCase                  # Step 3-5 output, attached for reviewer context
    overall_urgency: str                            # rolled-up single label for quick scanning
    generated_at: str
    requires_human_review: bool                     # always True — see design note below

    def to_dict(self) -> dict:
        """Serialization for the API response / frontend consumption
        (Shanmukh's UI needs this exact shape — matches Contracts/orchestration.md)."""
        return {
            "case_id": self.case_id,
            "equipment_type": self.equipment_type,
            "issue_description": self.issue_description,
            "routed_agents": self.routed_agents,
            "findings": {
                "safety": asdict(self.safety_finding) if self.safety_finding else None,
                "compliance": asdict(self.compliance_finding) if self.compliance_finding else None,
                "maintenance": asdict(self.maintenance_finding) if self.maintenance_finding else None,
            },
            "similarity": {
                "band": self.banded_similarity.band.value,
                "top_similarity": self.banded_similarity.top_similarity,
                "candidates": self.banded_similarity.candidates,
                "requires_scrutiny": self.banded_similarity.requires_scrutiny,
            },
            "overall_urgency": self.overall_urgency,
            "generated_at": self.generated_at,
            "requires_human_review": self.requires_human_review,  # always True
        }


def run_routed_agents(
    routed_agents: List[str],
    issue_description: str,
    equipment_type: str,
    similar_cases: List[dict],
    matched_rule_facts: Optional[List[dict]] = None,
) -> dict:
    """
    Calls only the agents the taxonomy gate actually routed to (Step 2) —
    e.g. a slow bearing-wear issue only calls maintenance_agent, while a
    gas leak near hot work calls safety_agent + compliance_agent. Avoids
    running irrelevant agents on every case, which would be both slower
    and noisier in the final report.
    """
    results = {"safety": None, "compliance": None, "maintenance": None}

    if "safety" in routed_agents:
        results["safety"] = run_safety_agent(
            issue_description=issue_description,
            equipment_type=equipment_type,
            similar_cases=similar_cases,
        )

    if "compliance" in routed_agents:
        results["compliance"] = run_compliance_agent_on_issue(
            issue_description=issue_description,
            equipment_type=equipment_type,
            matched_rule_facts=matched_rule_facts,
        )

    if "maintenance" in routed_agents:
        results["maintenance"] = run_maintenance_agent(
            issue_description=issue_description,
            equipment_type=equipment_type,
            similar_cases=similar_cases,
        )

    return results


def compute_overall_urgency(
    safety_finding: Optional[SafetyFinding],
    compliance_finding: Optional[ComplianceFinding],
    maintenance_finding: Optional[MaintenanceFinding],
) -> str:
    """
    Rolls up a single urgency label for quick scanning in the frontend
    case list — full detail still lives in each individual finding.
    Safety severity dominates, matching the Step 6 priority ordering:
    a CRITICAL safety finding makes the whole case urgent regardless
    of what compliance/maintenance say.
    """
    if safety_finding and safety_finding.severity.value in ("critical", "high"):
        return "urgent"
    if compliance_finding and compliance_finding.is_violation:
        return "urgent"
    if safety_finding and safety_finding.severity.value == "moderate":
        return "moderate"
    if maintenance_finding and maintenance_finding.urgency == "urgent":
        return "moderate"
    return "routine"


def merge_report(
    case_id: str,
    equipment_type: str,
    issue_description: str,
    routed_agents: List[str],
    similar_cases: List[dict],
    matched_rule_facts: Optional[List[dict]] = None,
) -> MergedReport:
    """
    Main entry point — called by orchestration/main.py after the taxonomy
    gate (routing/taxonomy_gate.py) has decided which agents to route to
    and vector_store.query() has returned similar_cases.

    This is THE function that implements Step 6 end-to-end: run agents,
    band the similarity results, roll up urgency, assemble one report,
    ordered Safety -> Compliance -> Maintenance.
    """
    agent_results = run_routed_agents(
        routed_agents=routed_agents,
        issue_description=issue_description,
        equipment_type=equipment_type,
        similar_cases=similar_cases,
        matched_rule_facts=matched_rule_facts,
    )

    banded = band_case(similar_cases)

    overall_urgency = compute_overall_urgency(
        agent_results["safety"], agent_results["compliance"], agent_results["maintenance"]
    )

    return MergedReport(
        case_id=case_id,
        equipment_type=equipment_type,
        issue_description=issue_description,
        routed_agents=routed_agents,  # order here doesn't matter — dict above enforces display order
        safety_finding=agent_results["safety"],
        compliance_finding=agent_results["compliance"],
        maintenance_finding=agent_results["maintenance"],
        banded_similarity=banded,
        overall_urgency=overall_urgency,
        generated_at=datetime.utcnow().isoformat(),
        requires_human_review=True,  # hardcoded, always — Step 7 guarantee, same pattern as banding.py
    )


if __name__ == "__main__":
    sample_report = merge_report(
        case_id="case_001",
        equipment_type="compressor",
        issue_description="Unusual vibration and possible gas smell near Compressor K-01",
        routed_agents=["safety", "compliance", "maintenance"],
        similar_cases=[
            {"record_id": "abc123", "similarity": 0.88, "metadata": {"failure_mode": "seal leak"}},
        ],
        matched_rule_facts=[],
    )
    print(sample_report.to_dict())