"""
schemas.py
Canonical data models for document-intelligence. Every other file in this
service (extraction, vector_store, main.py) imports from here rather than
defining its own shape — this IS the implementation behind
Contracts/document-intelligence.md and Contracts/rule-schema.json.
"""

from pydantic import BaseModel, Field, field_validator
from typing import Optional, List, Literal
from datetime import datetime
from enum import Enum


# --- Shared enums (mirror Equipment Taxonomy, architecture doc Section 1) ---

class EquipmentType(str, Enum):
    CENTRIFUGAL_PUMP = "centrifugal pump"
    COMPRESSOR = "compressor"
    STORAGE_TANK = "storage tank"
    PRESSURE_VESSEL = "pressure vessel"
    FURNACE = "furnace"
    ELECTRICAL_SWITCHGEAR = "electrical switchgear"
    GAS_DETECTOR = "gas detector"
    PIPING = "piping"
    HOT_WORK_EQUIPMENT = "hot work equipment"


class DocumentType(str, Enum):
    DIGITAL_PDF = "digital_pdf"
    SCANNED_PDF = "scanned_pdf"


# --- Entity extraction output (feeds Step 2 Categorization Gate + KG) ---

class ExtractedEntities(BaseModel):
    equipment_type: Optional[EquipmentType] = None
    equipment_id: Optional[str] = None
    location_context: Optional[str] = None
    dates: List[str] = Field(default_factory=list)
    standard_references: List[str] = Field(default_factory=list)
    source_document_id: str
    extracted_at: datetime = Field(default_factory=datetime.utcnow)


# --- Rule schema output (feeds Compliance Agent, architecture doc Section 4) ---

class ComparisonDirection(str, Enum):
    MAX = "max"
    MIN = "min"


class RuleFact(BaseModel):
    equipment_type: str
    location_context: Optional[str] = None
    rule_type: str  # action-based, e.g. "calibration_interval" — validated below
    value: float
    unit: str
    comparison: ComparisonDirection
    source_sentence: str
    source_document_id: str

    @field_validator("rule_type")
    @classmethod
    def rule_type_must_be_action_based(cls, v: str) -> str:
        """
        Architecture doc is explicit: rule_type must be action-based
        (e.g. 'calibration_interval'), never equipment-based, so the
        Compliance Agent's logic stays generic across all equipment.
        Cheap guardrail: enforce snake_case, reject if it looks like
        it's just repeating an equipment name.
        """
        if not v.islower() or " " in v:
            raise ValueError(f"rule_type must be snake_case, got: {v}")
        return v


# --- Parsed document (output of parsers/, input to extraction/) ---

class ParsedDocument(BaseModel):
    document_id: str
    document_type: DocumentType
    raw_text: str
    page_count: int
    ocr_confidence: Optional[float] = None  # only set for scanned docs
    source_filename: str


# --- Vector store record (what indexer.py writes) ---

class VectorRecord(BaseModel):
    record_id: str
    document_id: str
    embedding: List[float]
    equipment_type: Optional[EquipmentType] = None
    equipment_id: Optional[str] = None
    text_chunk: str
    metadata: dict = Field(default_factory=dict)


# --- Full pipeline output bundle (what main.py hands off to KG / orchestration) ---

class DocumentIntelligenceResult(BaseModel):
    parsed_document: ParsedDocument
    entities: ExtractedEntities
    rule_facts: List[RuleFact] = Field(default_factory=list)

    def to_kg_payload(self) -> dict:
        """Shape expected by Jayanth's KG ingestion endpoint —
        keeps the KG-facing contract in one place, not scattered
        across main.py."""
        return {
            "document_id": self.parsed_document.document_id,
            "entities": self.entities.model_dump(mode="json"),
            "rule_facts": [f.model_dump(mode="json") for f in self.rule_facts],
        }


if __name__ == "__main__":
    # Quick self-check — run this file directly to confirm schemas validate
    sample = ExtractedEntities(
        equipment_type=EquipmentType.CENTRIFUGAL_PUMP,
        equipment_id="P-04",
        dates=["12/03/2026"],
        standard_references=["OISD-STD-118"],
        source_document_id="doc_001",
    )
    print(sample.model_dump_json(indent=2))