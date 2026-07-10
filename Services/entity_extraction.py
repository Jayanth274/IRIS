"""
Entity extraction service for IRIS using spaCy to extract domain-specific structured facts.
"""

from typing import List, Dict, Any
import spacy
from spacy.pipeline import EntityRuler
from pydantic import BaseModel, Field

from contracts.enums import EquipmentType, FailureMode


class EntityMatch(BaseModel):
    """
    Represents a matched entity with its surface text, character offsets, and surrounding sentence context.
    """
    text: str = Field(..., description="The exact matched text span in the original text.")
    start_char: int = Field(..., description="The start character index of the match.")
    end_char: int = Field(..., description="The end character index of the match.")
    context: str = Field(..., description="The sentence context surrounding the matched text.")


class EntityExtractionResult(BaseModel):
    """
    Structured results returned by the entity extraction service.
    """
    equipment_matches: List[EntityMatch] = Field(
        default_factory=list,
        description="Detailed matches of equipment types found in the text."
    )
    failure_mode_matches: List[EntityMatch] = Field(
        default_factory=list,
        description="Detailed matches of failure modes found in the text."
    )
    matched_equipment_types: List[EquipmentType] = Field(
        default_factory=list,
        description="Unique set of EquipmentType enums matched in the text."
    )
    matched_failure_modes: List[FailureMode] = Field(
        default_factory=list,
        description="Unique set of FailureMode enums matched in the text."
    )


# Source of truth mapping for enums to their validated synonyms
EQUIPMENT_SYNONYMS: Dict[EquipmentType, List[str]] = {
    EquipmentType.PUMP: [
        "pump", "pumps", "pumping unit", "centrifugal pump",
        "reciprocating pump", "positive displacement pump"
    ],
    EquipmentType.COMPRESSOR: [
        "compressor", "compressors", "compression unit", "centrifugal compressor",
        "reciprocating compressor", "screw compressor"
    ],
    EquipmentType.VALVE: [
        "valve", "valves", "control valve", "isolation valve",
        "gate valve", "globe valve", "ball valve", "check valve",
        "relief valve", "safety valve"
    ],
    EquipmentType.BOILER: [
        "boiler", "boilers", "steam generator", "water-tube boiler",
        "fire-tube boiler"
    ],
    EquipmentType.TURBINE: [
        "turbine", "turbines", "steam turbine", "gas turbine",
        "power turbine"
    ],
    EquipmentType.PIPING_SYSTEM: [
        "piping system", "piping", "pipes", "pipeline", "pipelines",
        "manifold", "header", "flowline", "transfer line"
    ],
    EquipmentType.HEAT_EXCHANGER: [
        "heat exchanger", "heat exchangers", "condenser", "reboiler",
        "cooler", "heater", "shell and tube exchanger", "plate exchanger"
    ],
    EquipmentType.PRESSURE_VESSEL: [
        "pressure vessel", "pressure vessels", "separator", "drum",
        "column", "tower", "reactor", "accumulator", "knock-out drum"
    ],
    EquipmentType.STORAGE_TANK: [
        "storage tank", "storage tanks", "tank", "tanks", "reservoir",
        "atmospheric tank", "dome roof tank"
    ]
}

FAILURE_MODE_SYNONYMS: Dict[FailureMode, List[str]] = {
    FailureMode.CAVITATION: [
        "cavitation", "cavitating", "vapor bubble collapse", "impeller pitting"
    ],
    FailureMode.CORROSION: [
        "corrosion", "corroding", "corroded", "rust", "rusting",
        "oxidation", "wall thinning", "pitting", "scaling",
        "sulfidation", "acid attack"
    ],
    FailureMode.FATIGUE: [
        "fatigue", "metal fatigue", "fatigue cracking", "cyclic stress failure",
        "structural fatigue"
    ],
    FailureMode.SEAL_FAILURE: [
        "seal failure", "failed seal", "leaking seal", "seal leak",
        "packing leak", "mechanical seal blowout", "O-ring failure",
        "gasket blowout"
    ],
    FailureMode.OVERHEATING: [
        "overheating", "overheated", "thermal overload", "high temperature excursion",
        "run-away temperature", "excessive heat"
    ],
    FailureMode.VIBRATION: [
        "vibration", "vibrating", "high vibration", "oscillation",
        "shaking", "resonance", "imbalance", "misalignment"
    ],
    FailureMode.LEAK: [
        "leak", "leaking", "leakage", "loss of containment",
        "product release", "weep", "seep", "seeping", "escape of fluid"
    ],
    FailureMode.FOULING: [
        "fouling", "fouled", "deposition", "plugging", "organic build-up",
        "coke deposition"
    ],
    FailureMode.BLOCKAGE: [
        "blockage", "blocked", "obstruction", "plug", "plugged",
        "clogging", "clogged", "restriction", "flow restriction"
    ]
}


# Initialize a clean spaCy pipeline
# We use a blank English pipeline to keep execution fast and deterministic
nlp = spacy.blank("en")
nlp.add_pipe("sentencizer")

patterns: List[Dict[str, Any]] = []

# Generate patterns for EquipmentType
for eq_type, synonyms in EQUIPMENT_SYNONYMS.items():
    for syn in synonyms:
        # Match case-insensitively by tokenizing the phrase and matching lowercased tokens
        pattern_tokens = [{"LOWER": t.text.lower()} for t in nlp.tokenizer(syn)]
        patterns.append({
            "label": f"EQUIPMENT:{eq_type.value}",
            "pattern": pattern_tokens
        })

# Generate patterns for FailureMode
for fail_mode, synonyms in FAILURE_MODE_SYNONYMS.items():
    for syn in synonyms:
        pattern_tokens = [{"LOWER": t.text.lower()} for t in nlp.tokenizer(syn)]
        patterns.append({
            "label": f"FAILURE_MODE:{fail_mode.value}",
            "pattern": pattern_tokens
        })

# Configure EntityRuler for pattern matching
# The labels are prefixed with 'EQUIPMENT:' and 'FAILURE_MODE:' to carry enum association
ruler = nlp.add_pipe("entity_ruler", config={"overwrite_ents": True})
ruler.add_patterns(patterns)


def extract_entities(text: str) -> EntityExtractionResult:
    """
    Extracts EquipmentType and FailureMode entities from the raw text using spaCy.

    Args:
        text (str): The raw text to process (e.g. incident report, maintenance logs).

    Returns:
        EntityExtractionResult: Structured object containing detailed matches and unique enums.
    """
    if not text:
        return EntityExtractionResult()

    doc = nlp(text)
    
    equipment_matches: List[EntityMatch] = []
    failure_mode_matches: List[EntityMatch] = []
    
    matched_equipment_set = set()
    matched_failure_set = set()

    for ent in doc.ents:
        # Locate the sentence containing the matched entity to act as surrounding context
        context_str = ent.sent.text.strip() if ent.sent else text[max(0, ent.start_char - 50):min(len(text), ent.end_char + 50)]
        
        match_obj = EntityMatch(
            text=ent.text,
            start_char=ent.start_char,
            end_char=ent.end_char,
            context=context_str
        )
        
        label_parts = ent.label_.split(":", 1)
        if len(label_parts) == 2:
            prefix, enum_val = label_parts
            if prefix == "EQUIPMENT":
                equipment_matches.append(match_obj)
                try:
                    matched_equipment_set.add(EquipmentType(enum_val))
                except ValueError:
                    pass
            elif prefix == "FAILURE_MODE":
                failure_mode_matches.append(match_obj)
                try:
                    matched_failure_set.add(FailureMode(enum_val))
                except ValueError:
                    pass

    return EntityExtractionResult(
        equipment_matches=equipment_matches,
        failure_mode_matches=failure_mode_matches,
        matched_equipment_types=sorted(list(matched_equipment_set), key=lambda x: x.value),
        matched_failure_modes=sorted(list(matched_failure_set), key=lambda x: x.value)
    )
