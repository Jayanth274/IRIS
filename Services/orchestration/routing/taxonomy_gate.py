"""
taxonomy_gate.py
Implements Step 2 (Categorization Gate) — the first gate every issue
passes through. Looks up equipment type in the Equipment Taxonomy
(architecture doc Section 1), determines routing based on failure mode
signals in the issue text, and returns which agent(s) should be triggered.

Can route to multiple agents at once — e.g. hot work near a gas leak
routes to Safety + Compliance (matches the doc's explicit example).
"""

from dataclasses import dataclass
from typing import List, Set
from enum import Enum


class AgentType(str, Enum):
    SAFETY = "safety"
    COMPLIANCE = "compliance"
    MAINTENANCE = "maintenance"


@dataclass
class RoutingDecision:
    equipment_type: str
    routed_agents: List[str]
    reasoning: str  # shown to reviewer / useful for demo — explains WHY these agents


# Direct implementation of the Equipment Taxonomy table, architecture
# doc Section 1. Base routing per equipment type — this is the default
# BEFORE any issue-text signals adjust it (see _apply_text_signals below).
EQUIPMENT_TAXONOMY_ROUTING = {
    "centrifugal pump": {AgentType.MAINTENANCE},
    "compressor": {AgentType.MAINTENANCE, AgentType.SAFETY},
    "storage tank": {AgentType.MAINTENANCE, AgentType.SAFETY, AgentType.COMPLIANCE},
    "pressure vessel": {AgentType.SAFETY, AgentType.COMPLIANCE},
    "furnace": {AgentType.MAINTENANCE, AgentType.SAFETY},
    "electrical switchgear": {AgentType.MAINTENANCE, AgentType.SAFETY},
    "gas detector": {AgentType.COMPLIANCE},
    "piping": {AgentType.MAINTENANCE, AgentType.SAFETY},
    "hot work equipment": {AgentType.SAFETY, AgentType.COMPLIANCE},
}

# Signals in issue text that ADD an agent beyond the equipment's default
# routing — this is what implements "hot work near a gas leak -> Safety +
# Compliance" style cross-cutting cases, where the base equipment type
# alone wouldn't capture the full picture (e.g. a pump issue that
# mentions "near hot work permit" still needs Safety+Compliance added).
ESCALATION_KEYWORDS = {
    AgentType.SAFETY: ["gas", "leak", "fire", "explosion", "toxic", "flame", "arc", "smell"],
    AgentType.COMPLIANCE: ["permit", "overdue", "expired", "violation", "regulation", "calibration"],
}


def get_base_routing(equipment_type: str) -> Set[AgentType]:
    """
    Direct taxonomy lookup. Defaults to Maintenance-only for unknown
    equipment types rather than raising an error — a hackathon demo
    should degrade gracefully, not crash, on an equipment type outside
    the 9 in the taxonomy table.
    """
    normalized = equipment_type.lower().strip()
    return set(EQUIPMENT_TAXONOMY_ROUTING.get(normalized, {AgentType.MAINTENANCE}))


def apply_text_signals(base_agents: Set[AgentType], issue_description: str) -> Set[AgentType]:
    """
    Scans issue text for escalation keywords and ADDS agents beyond the
    equipment default — never removes an agent the taxonomy already
    requires. This is deliberately additive-only: taxonomy routing is a
    floor, not a ceiling, matching the doc's framing that routing is
    about NOT missing danger, so keyword signals should only expand
    caution, never reduce it.
    """
    text_lower = issue_description.lower()
    agents = set(base_agents)

    for agent_type, keywords in ESCALATION_KEYWORDS.items():
        if any(keyword in text_lower for keyword in keywords):
            agents.add(agent_type)

    return agents


def route_issue(equipment_type: str, issue_description: str) -> RoutingDecision:
    """
    Main entry point, called by orchestration/main.py as the FIRST step
    when a new issue comes in — before vector_store.query(), before any
    agent runs. Its output (routed_agents) feeds directly into
    merge/report_merger.py's run_routed_agents().
    """
    base_agents = get_base_routing(equipment_type)
    final_agents = apply_text_signals(base_agents, issue_description)

    added_by_text = final_agents - base_agents
    reasoning = _build_reasoning(equipment_type, base_agents, added_by_text)

    # Order matters for downstream display consistency — always emit in
    # priority order even though report_merger.py enforces its own
    # ordering independently (two guarantees > one, same pattern as
    # elsewhere in this service)
    ordered_agents = [a.value for a in [AgentType.SAFETY, AgentType.COMPLIANCE, AgentType.MAINTENANCE]
                       if a in final_agents]

    return RoutingDecision(
        equipment_type=equipment_type,
        routed_agents=ordered_agents,
        reasoning=reasoning,
    )


def _build_reasoning(
    equipment_type: str,
    base_agents: Set[AgentType],
    added_by_text: Set[AgentType],
) -> str:
    base_names = ", ".join(a.value for a in base_agents) or "none"
    reasoning = f"Equipment type '{equipment_type}' defaults to: {base_names}."
    if added_by_text:
        added_names = ", ".join(a.value for a in added_by_text)
        reasoning += f" Escalated to also include {added_names} based on issue description signals."
    return reasoning


if __name__ == "__main__":
    # Matches the architecture doc's own example: hot work near a gas leak
    decision = route_issue(
        equipment_type="hot work equipment",
        issue_description="Welding operation reported near a suspected gas leak in the unit.",
    )
    print(decision)

    # Simple case: routine pump issue, no escalation signals
    decision2 = route_issue(
        equipment_type="centrifugal pump",
        issue_description="Slight increase in bearing temperature noted during routine check.",
    )
    print(decision2)