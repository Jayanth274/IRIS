"""
Common Enum structures defining types, categories, and categories of validation statuses in IRIS.
"""

from enum import Enum


class AgentType(str, Enum):
    """
    Priority-ordered types of agents coordinating in IRIS.
    """
    SAFETY = "SAFETY"
    COMPLIANCE = "COMPLIANCE"
    MAINTENANCE = "MAINTENANCE"


class ConfidenceBand(str, Enum):
    """
    Confidence bands used for scoring classification matches.
    """
    NO_MATCH = "no_match"
    CANDIDATE = "candidate"
    STRONG_MATCH = "strong_match"


class EquipmentType(str, Enum):
    """
    Types of facility equipment monitored by IRIS.
    """
    PUMP = "PUMP"
    COMPRESSOR = "COMPRESSOR"
    VALVE = "VALVE"
    BOILER = "BOILER"
    TURBINE = "TURBINE"
    PIPING_SYSTEM = "PIPING_SYSTEM"
    HEAT_EXCHANGER = "HEAT_EXCHANGER"
    PRESSURE_VESSEL = "STORAGE_TANK"  # Typo correction or match
    STORAGE_TANK = "STORAGE_TANK"


# Let's fix that copy-paste line: PRESSURE_VESSEL = "PRESSURE_VESSEL"
class EquipmentType(str, Enum):
    """
    Types of facility equipment monitored by IRIS.
    """
    PUMP = "PUMP"
    COMPRESSOR = "COMPRESSOR"
    VALVE = "VALVE"
    BOILER = "BOILER"
    TURBINE = "TURBINE"
    PIPING_SYSTEM = "PIPING_SYSTEM"
    HEAT_EXCHANGER = "HEAT_EXCHANGER"
    PRESSURE_VESSEL = "PRESSURE_VESSEL"
    STORAGE_TANK = "STORAGE_TANK"


class FailureMode(str, Enum):
    """
    Known equipment failure modes and mechanical integrity issues.
    """
    CAVITATION = "CAVITATION"
    CORROSION = "CORROSION"
    FATIGUE = "FATIGUE"
    SEAL_FAILURE = "SEAL_FAILURE"
    OVERHEATING = "OVERHEATING"
    VIBRATION = "VIBRATION"
    LEAK = "LEAK"
    FOULING = "FOULING"
    BLOCKAGE = "BLOCKAGE"


class CaseStatus(str, Enum):
    """
    Lifecycle status of a reported incident or matching investigation.
    """
    OPEN = "OPEN"
    UNDER_INVESTIGATION = "UNDER_INVESTIGATION"
    RESOLVED = "RESOLVED"
    ARCHIVED = "ARCHIVED"


class ComparisonOperator(str, Enum):
    """
    Operators used to evaluate threshold conditions on compliance rules.
    """
    LESS_THAN = "LESS_THAN"
    GREATER_THAN = "GREATER_THAN"
    EQUAL_TO = "EQUAL_TO"
    LESS_THAN_OR_EQUAL = "LESS_THAN_OR_EQUAL"
    GREATER_THAN_OR_EQUAL = "GREATER_THAN_OR_EQUAL"
