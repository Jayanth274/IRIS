"""
rule_schema_extractor.py
Implements the 6-field Rule Extraction Schema (architecture doc, Section 4).
Turns regulation text into structured, computable facts for the
Compliance Agent — this is what lets compliance checking be automatic
and generic instead of hardcoded per regulation.
"""

import json
import re
from dataclasses import dataclass, asdict
from typing import Optional, List

import anthropic
from config.settings import USE_MOCK_KG

client = anthropic.Anthropic()  # picks up ANTHROPIC_API_KEY from env

RULE_TRIGGER_WORDS = [
    "shall", "must", "required to", "not exceeding",
    "at least", "no later than", "within",
]

COMPARISON_CUES = {
    "not exceeding": "max",
    "no more than": "max",
    "at most": "max",
    "within": "max",
    "at least": "min",
    "no less than": "min",
    "minimum of": "min",
}

RULE_EXTRACTION_PROMPT = """You are a regulation-parsing engine. Extract structured facts from the
regulation sentence below using EXACTLY this 6-field schema. Respond with
ONLY a JSON array (no prose, no markdown fences), one object per rule found.
If the sentence contains no computable rule, return [].

Schema fields:
- equipment_type: the equipment the rule applies to (lowercase, singular)
- location_context: where the rule applies (e.g. "hazardous areas"), or null
- rule_type: action-based label, e.g. "calibration_interval", "inspection_interval" (snake_case, reusable — never equipment-specific)
- value: the numeric value (number, not string)
- unit: the unit (e.g. "days", "months")
- comparison: "max" or "min" — max if the rule sets an upper bound (e.g. "not exceeding"), min if it sets a lower bound (e.g. "at least")

Sentence:
\"\"\"{sentence}\"\"\"
"""


@dataclass
class RuleFact:
    equipment_type: str
    location_context: Optional[str]
    rule_type: str
    value: float
    unit: str
    comparison: str
    source_sentence: str  # traceability back to the regulation doc


def split_into_sentences(text: str) -> List[str]:
    # Simple splitter — good enough for regulation PDFs (short, formal sentences)
    return [s.strip() for s in re.split(r'(?<=[.;])\s+', text) if s.strip()]


def looks_like_a_rule(sentence: str) -> bool:
    """Cheap pre-filter so we don't burn an LLM call on every sentence —
    only preambles/definitions get skipped, actual rule sentences go to the LLM."""
    lower = sentence.lower()
    return any(trigger in lower for trigger in RULE_TRIGGER_WORDS)


def extract_rule_facts_from_sentence(sentence: str) -> List[RuleFact]:
    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=500,
        messages=[{"role": "user", "content": RULE_EXTRACTION_PROMPT.format(sentence=sentence)}],
    )
    raw_text = response.content[0].text.strip()

    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError:
        # Model didn't return clean JSON — skip this sentence rather than crash the batch
        return []

    facts = []
    for item in parsed:
        try:
            facts.append(RuleFact(
                equipment_type=item["equipment_type"],
                location_context=item.get("location_context"),
                rule_type=item["rule_type"],
                value=float(item["value"]),
                unit=item["unit"],
                comparison=item["comparison"],
                source_sentence=sentence,
            ))
        except (KeyError, ValueError, TypeError):
            continue  # malformed rule — drop it, don't poison the batch
    return facts


def extract_rule_facts_from_document(parsed_text: str) -> List[RuleFact]:
    """
    Main entry point. Called by main.py on every regulation document at
    ingestion (Compliance Agent's continuous check, Section 3 of the doc).
    """
    sentences = split_into_sentences(parsed_text)
    candidate_sentences = [s for s in sentences if looks_like_a_rule(s)]

    all_facts = []
    for sentence in candidate_sentences:
        all_facts.extend(extract_rule_facts_from_sentence(sentence))
    return all_facts


def to_json(facts: List[RuleFact]) -> str:
    """Serialize for handoff to KG (Jayanth) — this becomes the structured
    fact the Compliance Agent later diffs against plant records."""
    return json.dumps([asdict(f) for f in facts], indent=2)


if __name__ == "__main__":
    sample_doc = (
        "Gas detectors installed in hazardous areas shall be calibrated at "
        "intervals not exceeding 30 days. Pressure relief valves on storage "
        "tanks shall be inspected at least once every 12 months."
    )
    facts = extract_rule_facts_from_document(sample_doc)
    print(to_json(facts))