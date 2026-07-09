"""
Pydantic model representing a match/candidate result between an issue and historical case or regulation.
"""

from pydantic import BaseModel, Field, model_validator
from contracts.enums import ConfidenceBand


class MatchResult(BaseModel):
    """
    Schema representing a match relationship between an issue and a matched historical case or regulation.
    """
    id: str = Field(..., description="Unique identifier for the match record.")
    issue_id: str = Field(..., description="ID of the source issue.")
    matched_entity_id: str = Field(..., description="ID of the matched historical case or compliance rule.")
    match_type: str = Field(..., description="Type of the matched entity (e.g., 'historical_case', 'compliance_rule').")
    similarity_score: float = Field(..., description="Calculated similarity score between 0.0 and 1.0.")
    confidence_band: ConfidenceBand = Field(..., description="Categorized confidence band for the match.")
    rationale: str = Field(..., description="Justification explaining why the match is valid.")

    @model_validator(mode="after")
    def validate_match(self) -> "MatchResult":
        """
        Validates that similarity score is between 0.0 and 1.0 and matches the confidence band.
        """
        score = self.similarity_score
        if not (0.0 <= score <= 1.0):
            raise ValueError("similarity_score must be between 0.0 and 1.0")

        if score < 0.6:
            expected_band = ConfidenceBand.NO_MATCH
        elif score < 0.85:
            expected_band = ConfidenceBand.CANDIDATE
        else:
            expected_band = ConfidenceBand.STRONG_MATCH

        if self.confidence_band != expected_band:
            raise ValueError(
                f"confidence_band '{self.confidence_band.value}' does not match "
                f"similarity_score {score} (expected '{expected_band.value}')"
            )

        return self
