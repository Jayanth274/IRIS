"""
test_orchestration.py
Tests the orchestration service: taxonomy_gate (Step 2), banding (Step 5),
and report_merger (Step 6). These are pure-logic tests — no HTTP server,
no real agent LLM calls — fast enough to run on every commit.
"""

import pytest

from routing.taxonomy_gate import route_issue, get_base_routing, AgentType
from confidence.banding import band_case, band_from_similarity, ConfidenceBand
from merge.report_merger import merge_report, compute_overall_urgency
from agents.safety_agent import SafetyFinding, SeverityLevel
from agents.compliance_agent import ComplianceFinding


# --- taxonomy_gate tests ---

def test_get_base_routing_matches_taxonomy_table():
    """Locks in the Equipment Taxonomy table from the architecture doc —
    if this test breaks, someone changed routing logic without updating
    the doc, or vice versa."""
    assert get_base_routing("centrifugal pump") == {AgentType.MAINTENANCE}
    assert get_base_routing("gas detector") == {AgentType.COMPLIANCE}
    assert AgentType.SAFETY in get_base_routing("pressure vessel")
    assert AgentType.COMPLIANCE in get_base_routing("pressure vessel")


def test_route_issue_hot_work_near_gas_leak_routes_safety_and_compliance():
    """The architecture doc's own explicit example — hot work near a gas
    leak must route to Safety + Compliance."""
    decision = route_issue(
        equipment_type="hot work equipment",
        issue_description="Welding near a suspected gas leak in the unit.",
    )
    assert "safety" in decision.routed_agents
    assert "compliance" in decision.routed_agents


def test_route_issue_never_removes_taxonomy_agents():
    """Additive-only guarantee — text signals can add agents but must
    never remove ones the taxonomy already requires."""
    decision = route_issue(
        equipment_type="pressure vessel",
        issue_description="Routine check, nothing unusual noted.",
    )
    assert "safety" in decision.routed_agents
    assert "compliance" in decision.routed_agents


def test_route_issue_unknown_equipment_defaults_to_maintenance():
    decision = route_issue(
        equipment_type="unknown widget",
        issue_description="Something seems off.",
    )
    assert decision.routed_agents == ["maintenance"]


# --- banding tests ---

@pytest.mark.parametrize("similarity,expected", [
    (0.5, ConfidenceBand.NO_MATCH),
    (0.7, ConfidenceBand.CANDIDATE),
    (0.9, ConfidenceBand.STRONG_MATCH),
])
def test_band_from_similarity(similarity, expected):
    assert band_from_similarity(similarity) == expected


def test_band_case_empty_candidates_is_no_match():
    result = band_case([])
    assert result.band == ConfidenceBand.NO_MATCH
    assert result.auto_apply_allowed is False


def test_band_case_never_allows_auto_apply():
    """The core guarantee — regardless of similarity score, auto_apply_allowed
    must ALWAYS be False. This is the test that would catch a future
    regression of the 'decision-support not decision-making' principle."""
    for similarity in [0.1, 0.5, 0.65, 0.86, 0.99, 1.0]:
        candidates = [{"record_id": "x", "similarity": similarity}]
        result = band_case(candidates)
        assert result.auto_apply_allowed is False


# --- report_merger tests ---

def test_compute_overall_urgency_critical_safety_is_urgent():
    safety = SafetyFinding(
        severity=SeverityLevel.CRITICAL, hazard_type="fire risk",
        reasoning="test", similar_incident_ids=[], immediate_action_required=True,
    )
    urgency = compute_overall_urgency(safety, None, None)
    assert urgency == "urgent"


def test_compute_overall_urgency_compliance_violation_is_urgent():
    compliance = ComplianceFinding(
        is_violation=True, rule_reference="calibration_interval",
        reasoning="overdue", days_overdue=5, flagged_to="department_head",
    )
    urgency = compute_overall_urgency(None, compliance, None)
    assert urgency == "urgent"


def test_compute_overall_urgency_no_findings_is_routine():
    urgency = compute_overall_urgency(None, None, None)
    assert urgency == "routine"


def test_merge_report_always_requires_human_review():
    """Second independent guarantee of the same principle as banding's
    auto_apply_allowed — must always be True, no code path sets it False."""
    report = merge_report(
        case_id="case_test",
        equipment_type="compressor",
        issue_description="Vibration noted.",
        routed_agents=["maintenance"],
        similar_cases=[],
        matched_rule_facts=[],
    )
    assert report.requires_human_review is True


def test_merge_report_only_runs_routed_agents():
    """If taxonomy gate only routed to maintenance, safety/compliance
    findings must be None — asserts agents aren't run unnecessarily."""
    report = merge_report(
        case_id="case_test_2",
        equipment_type="centrifugal pump",
        issue_description="Routine bearing check.",
        routed_agents=["maintenance"],
        similar_cases=[],
        matched_rule_facts=[],
    )
    assert report.maintenance_finding is not None
    assert report.safety_finding is None
    assert report.compliance_finding is None