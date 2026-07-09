"""
Pydantic model representing an agent's response/output in IRIS.
"""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field, model_validator
from contracts.enums import AgentType, ConfidenceBand


class AgentResponse(BaseModel):
    """
    Schema representing the output or recommendation produced by an agent.
    """
    id: str = Field(..., description="Unique identifier for this agent response.")
    issue_id: str = Field(..., description="ID of the reported issue this response addresses.")
    agent_type: AgentType = Field(..., description="The type of agent that produced the response.")
    response_text: str = Field(..., description="Detailed textual recommendation or analysis.")
    confidence_score: float = Field(..., description="Calculated confidence score between 0.0 and 1.0.")
    confidence_band: ConfidenceBand = Field(..., description="The band corresponding to the confidence score.")
    human_reviewed: bool = Field(default=False, description="Flag indicating if a human has reviewed the agent response.")
    human_decision: Optional[str] = Field(default=None, description="Action or decision made by the human reviewer.")
    reviewed_by: Optional[str] = Field(default=None, description="Identifier of the human reviewer.")
    reviewed_at: Optional[datetime] = Field(default=None, description="Timestamp of when the review occurred.")

    @model_validator(mode="after")
    def validate_agent_response(self) -> "AgentResponse":
        """
        Validates that:
        1. Confidence score matches the expected confidence band range.
        2. If human_reviewed is True, all other human review details are populated.
        """
        # 1. Validate confidence score range and matching band
        score = self.confidence_score
        if not (0.0 <= score <= 1.0):
            raise ValueError("confidence_score must be between 0.0 and 1.0")

        if score < 0.6:
            expected_band = ConfidenceBand.NO_MATCH
        elif score < 0.85:
            expected_band = ConfidenceBand.CANDIDATE
        else:
            expected_band = ConfidenceBand.STRONG_MATCH

        if self.confidence_band != expected_band:
            raise ValueError(
                f"confidence_band '{self.confidence_band.value}' does not match "
                f"confidence_score {score} (expected '{expected_band.value}')"
            )

        # 2. Validate human review completeness
        if self.human_reviewed:
            missing_fields = []
            if self.human_decision is None:
                missing_fields.append("human_decision")
            if self.reviewed_by is None:
                missing_fields.append("reviewed_by")
            if self.reviewed_at is None:
                missing_fields.append("reviewed_at")

            if missing_fields:
                raise ValueError(
                    f"When human_reviewed is True, the following fields must be set: "
                    f"{', '.join(missing_fields)}"
                )

        return self
