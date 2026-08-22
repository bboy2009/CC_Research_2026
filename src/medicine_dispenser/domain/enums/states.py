"""Central product-domain state values."""

from enum import StrEnum


class CompartmentLifecycle(StrEnum):
    """Business lifecycle of a removable physical compartment."""

    AVAILABLE_EMPTY = "AVAILABLE_EMPTY"
    LOADED = "LOADED"
    VERIFIED = "VERIFIED"
    DUE = "DUE"
    PRESENTED = "PRESENTED"
    REMOVED = "REMOVED"
    RETURNED = "RETURNED"
    ERROR = "ERROR"


class ScheduledDoseState(StrEnum):
    """State of one concrete medication occurrence."""

    SCHEDULED = "SCHEDULED"
    PREPARING = "PREPARING"
    WAITING_FOR_ACCESS = "WAITING_FOR_ACCESS"
    POSITIONING_INSPECTION = "POSITIONING_INSPECTION"
    INSPECTING = "INSPECTING"
    VERIFIED = "VERIFIED"
    POSITIONING_HANDOFF = "POSITIONING_HANDOFF"
    READY_FOR_PICKUP = "READY_FOR_PICKUP"  # legacy pre-V4 presentation state
    DISPENSED = "DISPENSED"
    COLLECTED = "COLLECTED"
    NOT_COLLECTED = "NOT_COLLECTED"
    AMBIGUOUS_PICKUP = "AMBIGUOUS_PICKUP"
    BLOCKED = "BLOCKED"
    FAILED = "FAILED"


class StationLHandoffState(StrEnum):
    """Physical safety/presence state at fixed Station L."""

    EMPTY = "EMPTY"
    FULLY_PRESENT = "FULLY_PRESENT"
    UNSAFE_PARTIAL = "UNSAFE_PARTIAL"
    UNKNOWN = "UNKNOWN"


class InspectionOutcome(StrEnum):
    """High-level result of a medication inspection."""

    MATCH = "MATCH"
    MISMATCH = "MISMATCH"
    AMBIGUOUS = "AMBIGUOUS"
    UNKNOWN = "UNKNOWN"


class PickupOutcome(StrEnum):
    """Outcome of pickup/removal evidence evaluation."""

    COLLECTED = "COLLECTED"
    NOT_COLLECTED = "NOT_COLLECTED"
    AMBIGUOUS = "AMBIGUOUS"


class AlertSeverity(StrEnum):
    """Severity used by product alerts."""

    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class AlertState(StrEnum):
    """Lifecycle state of an alert."""

    ACTIVE = "ACTIVE"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    RESOLVED = "RESOLVED"
