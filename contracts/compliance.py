"""
Pydantic model representing an extracted/formalized compliance rule.
"""

from pydantic import BaseModel, Field
from contracts.enums import EquipmentType, ComparisonOperator


class ComplianceRule(BaseModel):
    """
    Schema representing a compliance requirement rule or regulation constraint.
    """
    id: str = Field(..., description="Unique identifier for the compliance rule.")
    rule_name: str = Field(..., description="Short descriptive name of the rule.")
    regulation_source: str = Field(..., description="Source regulatory publication or standard (e.g., OSHA 1910.119).")

    # 6-field structured schema
    equipment_type: EquipmentType = Field(..., description="The type of plant equipment targeted by the rule.")
    location_context: str = Field(..., description="Location constraint or operational context applicability.")
    rule_type: str = Field(..., description="Category/type of threshold (e.g., maximum_pressure, inspection_frequency).")
    value: float = Field(..., description="Numerical constraint limit value.")
    unit: str = Field(..., description="Unit of measurement for the threshold value.")
    comparison: ComparisonOperator = Field(..., description="Comparison operation mapping the threshold limit.")
