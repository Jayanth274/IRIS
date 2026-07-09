"""
Pydantic model representing a reported problem/incident in a facility.
"""

from datetime import datetime
from pydantic import BaseModel, Field
from contracts.enums import EquipmentType, FailureMode, CaseStatus


class Issue(BaseModel):
    """
    Schema representing a reported problem or incident in a facility.
    """
    id: str = Field(..., description="Unique identifier (UUID or specific code) for the issue.")
    title: str = Field(..., description="Short summary/title of the reported issue.")
    description: str = Field(..., description="Detailed description of the incident logs or problem description.")
    equipment_type: EquipmentType = Field(..., description="Type of facility equipment affected.")
    failure_mode: FailureMode = Field(..., description="The mechanical integrity failure mode observed.")
    location_context: str = Field(..., description="Specific area or unit context where the issue occurred (e.g. Crude Unit 1).")
    reported_at: datetime = Field(..., description="Timestamp of when the issue was reported.")
    status: CaseStatus = Field(default=CaseStatus.OPEN, description="Lifecycle status of the reported issue case.")
