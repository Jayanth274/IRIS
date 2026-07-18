from dataclasses import dataclass
from typing import Optional, List


@dataclass
class CaseRecord:
    case_id: str
    equipment_type: str
    failure_mode: str
    description: str
    resolution: Optional[str] = None
    embedding_vector: Optional[List[float]] = None
    timestamp: Optional[str] = None
"""
Data shapes mirroring the KG schema (schema itself owned by jayanth -
sync with him before changing field names here).
"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class CaseRecord:
    case_id: str
    equipment_type: str
    failure_mode: str
    description: str
    resolution: Optional[str] = None
    embedding_vector: Optional[list] = field(default=None)
    timestamp: Optional[str] = None
