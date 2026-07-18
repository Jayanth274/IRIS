"""
compliance_agent.py
Two responsibilities per the architecture doc:
1. On-demand: assess whether a reported issue has a compliance dimension
   (part of Step 6's multi-agent response, when routed here by the taxonomy gate)
2. Continuous (Section 3): checks EVERY new record automatically at ingestion
   against RuleFacts extracted by rule_schema_extractor.py, flags overdue
   items to the department head WITHOUT being asked.

Ordered SECOND in the merged report — real violations, rarely
seconds-matter urgent (per Section 6, Step 6 ordering).
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import List, Optional


@dataclass
class ComplianceFinding:
    is_violation: bool
    rule_reference: Optional[str]     # e.g. "OISD-STD-118" or rule_type
    reasoning: str
    days_overdue: Optional[int]       # None if not a time-based overdue check
    flagged_to: Optional[str]         # e.g. "department_head" — who gets notified


UNIT_TO_DAYS = {
    "days": 1,
    "months": 30,
    "years": 365,
}


def check_overdue(
    rule_value: float,
    rule_unit: str,
    rule_comparison: str,
    last_action_date: datetime,
    reference_date: Optional[datetime] = None,
) -> Optional[int]:
    """
    Generic overdue check — works against ANY rule_fact regardless of
    what equipment or regulation it came from, because rule_type is
    action-based (architecture doc Section 4: 'the Compliance Agent's
    is this overdue logic stays generic, no custom code per rule').
    """
    reference_date = reference_date or datetime.utcnow()

    if rule_comparison != "max":
        # "min" rules (e.g. "at least 12 months apart") aren't overdue
        # checks in the same sense — skip for MVP, handle separately if needed
        return None

    days_per_unit = UNIT_TO_DAYS.get(rule_unit, 1)
    allowed_interval_days = rule_value * days_per_unit
    deadline = last_action_date + timedelta(days=allowed_interval_days)

    days_overdue = (reference_date - deadline).days
    return days_overdue if days_overdue > 0 else None


def run_compliance_agent_on_issue(
    issue_description: str,
    equipment_type: str,
    matched_rule_facts: Optional[List[dict]] = None,
) -> ComplianceFinding:
    """
    On-demand path — called when the taxonomy gate routes an issue to
    Compliance (Step 6). matched_rule_facts are RuleFact records for this
    equipment_type, pulled from the KG (Jayanth's layer) by orchestration
    before calling this agent.
    """
    matched_rule_facts = matched_rule_facts or []

    if not matched_rule_facts:
        return ComplianceFinding(
            is_violation=False,
            rule_reference=None,
            reasoning=f"No applicable compliance rules found for {equipment_type} in current KG.",
            days_overdue=None,
            flagged_to=None,
        )

    # Check each applicable rule for this equipment against the issue context
    for rule in matched_rule_facts:
        last_action = rule.get("last_action_date")
        if not last_action:
            continue
        last_action_date = datetime.fromisoformat(last_action)
        days_overdue = check_overdue(
            rule_value=rule["value"],
            rule_unit=rule["unit"],
            rule_comparison=rule["comparison"],
            last_action_date=last_action_date,
        )
        if days_overdue:
            return ComplianceFinding(
                is_violation=True,
                rule_reference=rule.get("rule_type"),
                reasoning=(
                    f"{rule['rule_type']} for {equipment_type} is "
                    f"{days_overdue} day(s) overdue (limit: {rule['value']} {rule['unit']})."
                ),
                days_overdue=days_overdue,
                flagged_to="department_head",
            )

    return ComplianceFinding(
        is_violation=False,
        rule_reference=None,
        reasoning=f"All applicable rules for {equipment_type} are within compliance.",
        days_overdue=None,
        flagged_to=None,
    )


def run_continuous_check(record: dict, rule_facts: List[dict]) -> List[ComplianceFinding]:
    """
    Continuous path (Section 3 of architecture doc) — called at ingestion
    time for EVERY new record, not on-demand. Compares the record's
    structured facts against ALL applicable rule_facts, flags overdue
    items proactively to the department head.

    This is what makes compliance checking automatic rather than
    something someone has to remember to ask for.
    """
    findings = []
    equipment_type = record.get("equipment_type")
    applicable_rules = [r for r in rule_facts if r.get("equipment_type") == equipment_type]

    for rule in applicable_rules:
        last_action = record.get("last_action_date")
        if not last_action:
            continue
        last_action_date = datetime.fromisoformat(last_action)
        days_overdue = check_overdue(
            rule_value=rule["value"],
            rule_unit=rule["unit"],
            rule_comparison=rule["comparison"],
            last_action_date=last_action_date,
        )
        if days_overdue:
            findings.append(ComplianceFinding(
                is_violation=True,
                rule_reference=rule.get("rule_type"),
                reasoning=f"Proactive check: {rule['rule_type']} overdue by {days_overdue} day(s).",
                days_overdue=days_overdue,
                flagged_to="department_head",
            ))

    return findings


if __name__ == "__main__":
    sample_rule = {
        "equipment_type": "gas detector",
        "rule_type": "calibration_interval",
        "value": 30,
        "unit": "days",
        "comparison": "max",
        "last_action_date": "2026-05-01T00:00:00",
    }
    finding = run_compliance_agent_on_issue(
        issue_description="Gas detector reading seems off",
        equipment_type="gas detector",
        matched_rule_facts=[sample_rule],
    )
    print(finding)