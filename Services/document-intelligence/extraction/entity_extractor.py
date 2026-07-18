"""
entity_extractor.py
Extracts equipment IDs, equipment types, dates, locations, personnel, and
standard references from parsed document text. Normalizes equipment
mentions against the Equipment Taxonomy so downstream routing (Step 2)
gets a clean, canonical equipment_type.
"""

import re
import json
from typing import Optional
from dataclasses import dataclass, asdict

from config.settings import USE_MOCK_KG

# --- Canonical equipment taxonomy (mirrors architecture doc Section 1) ---
EQUIPMENT_TAXONOMY = {
    "centrifugal pump": ["pump", "centrifugal pump", "p-", "pump-"],
    "compressor": ["compressor", "comp-", "k-"],
    "storage tank": ["storage tank", "tank", "tk-"],
    "pressure vessel": ["pressure vessel", "boiler", "v-", "pv-"],
    "furnace": ["furnace", "heater", "f-"],
    "electrical switchgear": ["switchgear", "breaker", "panel"],
    "gas detector": ["gas detector", "gas sensor", "gd-"],
    "piping": ["pipe", "piping", "flange", "joint"],
    "hot work equipment": ["hot work", "welding", "grinding"],
}

STANDARD_REF_PATTERN = re.compile(r"\b(OISD[- ]?[A-Z]*\d+|PESO[- ]?\d*|IS\s?\d{3,5})\b", re.IGNORECASE)
EQUIPMENT_ID_PATTERN = re.compile(r"\b([A-Z]{1,4}-\d{2,4}[A-Z]?)\b")
DATE_PATTERN = re.compile(r"\b(\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}-\d{2}-\d{2})\b")


@dataclass
class ExtractedEntities:
    equipment_type: Optional[str]
    equipment_id: Optional[str]
    location_context: Optional[str]
    dates: list
    standard_references: list
    raw_matches: dict  # debug/traceability


def normalize_equipment_type(text: str) -> Optional[str]:
    """Map free-text equipment mentions to a canonical taxonomy label."""
    text_lower = text.lower()
    for canonical, aliases in EQUIPMENT_TAXONOMY.items():
        for alias in aliases:
            if alias in text_lower:
                return canonical
    return None


def extract_equipment_id(text: str) -> Optional[str]:
    match = EQUIPMENT_ID_PATTERN.search(text)
    return match.group(1) if match else None


def extract_dates(text: str) -> list:
    return DATE_PATTERN.findall(text)


def extract_standard_references(text: str) -> list:
    return list(set(STANDARD_REF_PATTERN.findall(text)))


def extract_entities(parsed_text: str) -> ExtractedEntities:
    """
    Main entry point. Called by main.py after parsers/ produces raw text.
    Runs pattern-based extraction first (fast, deterministic); an LLM
    fallback can be layered in later for entities regex can't catch
    (e.g. free-text location descriptions).
    """
    equipment_type = normalize_equipment_type(parsed_text)
    equipment_id = extract_equipment_id(parsed_text)
    dates = extract_dates(parsed_text)
    standards = extract_standard_references(parsed_text)

    return ExtractedEntities(
        equipment_type=equipment_type,
        equipment_id=equipment_id,
        location_context=None,  # placeholder — filled by LLM pass if needed
        dates=dates,
        standard_references=standards,
        raw_matches={
            "equipment_id_match": equipment_id,
            "standards_found": standards,
        },
    )


def to_json(entities: ExtractedEntities) -> str:
    """Serialize for handoff to KG (Jayanth) and vector store."""
    return json.dumps(asdict(entities), indent=2)


if __name__ == "__main__":
    sample = "Pump-04 showed signs of bearing wear as per OISD-STD-118 on 12/03/2026."
    result = extract_entities(sample)
    print(to_json(result))