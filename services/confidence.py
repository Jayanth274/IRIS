"""
Utility service containing functions to handle confidence score calculations and banding.
"""

from contracts.enums import ConfidenceBand


def get_confidence_band(score: float) -> ConfidenceBand:
    """
    Categorizes a float confidence score (0.0 to 1.0) into a ConfidenceBand enum value.

    Args:
        score (float): A confidence score value. Must be between 0.0 and 1.0 inclusive.

    Returns:
        ConfidenceBand: The enum categorization corresponding to the score.

    Raises:
        ValueError: If the score is outside the range [0.0, 1.0].
    """
    if not (0.0 <= score <= 1.0):
        raise ValueError("Confidence score must be between 0.0 and 1.0 inclusive.")

    if score < 0.6:
        return ConfidenceBand.NO_MATCH
    elif score < 0.85:
        return ConfidenceBand.CANDIDATE
    else:
        return ConfidenceBand.STRONG_MATCH
