"""Central product-domain state values.

Presentation colours are deliberately absent. GREEN/RED/YELLOW/GREY belong to
read-model/UI projection, not persisted domain state.
"""

from enum import StrEnum


class ContainerLifecycle(StrEnum):
    AVAILABLE_EMPTY = "AVAILABLE_EMPTY"
    LOADED = "LOADED"
    VERIFIED = "VERIFIED"
    DUE = "DUE"
    PRESENTED = "PRESENTED"
    REMOVED = "REMOVED"
    RETURNED = "RETURNED"
    ERROR = "ERROR"


class ContainerContentValidity(StrEnum):
    UNKNOWN = "UNKNOWN"
    MATCHED = "MATCHED"
    MISMATCHED = "MISMATCHED"


class ContainerAssignmentState(StrEnum):
    UNASSIGNED = "UNASSIGNED"
    ASSIGNED = "ASSIGNED"


class ContainerPlacementTrust(StrEnum):
    UNTRUSTED = "UNTRUSTED"
    ASSERTED = "ASSERTED"
    SENSED = "SENSED"


class IdentityProvenance(StrEnum):
    UNKNOWN = "UNKNOWN"
    ASSERTED = "ASSERTED"
    SENSED = "SENSED"


class InspectionAuthorizationSource(StrEnum):
    """Evidence source that authorized an inspection decision.

    HUMAN_CONFIRMED is the explicit pre-production-vision-gate mode. A
    production model result may be recorded as advisory evidence without being
    the authorizing source until the empirical validation gate is enabled.
    """

    UNKNOWN = "UNKNOWN"
    HUMAN_CONFIRMED = "HUMAN_CONFIRMED"
    PRODUCTION_VISION = "PRODUCTION_VISION"
    SIMULATED = "SIMULATED"


class DispenseGroupingMode(StrEnum):
    TOGETHER = "TOGETHER"
    SEPARATE = "SEPARATE"


class StorageMatchMode(StrEnum):
    MANUAL = "MANUAL"
    AUTOMATIC = "AUTOMATIC"


class StorageAcceptanceOutcome(StrEnum):
    ACCEPTED_ASSIGNED = "ACCEPTED_ASSIGNED"
    ACCEPTED_UNASSIGNED = "ACCEPTED_UNASSIGNED"
    REJECTED = "REJECTED"


class ScheduledDoseState(StrEnum):
    SCHEDULED = "SCHEDULED"
    PREPARING = "PREPARING"
    WAITING_FOR_ACCESS = "WAITING_FOR_ACCESS"
    POSITIONING_INSPECTION = "POSITIONING_INSPECTION"
    INSPECTING = "INSPECTING"
    VERIFIED = "VERIFIED"
    POSITIONING_HANDOFF = "POSITIONING_HANDOFF"
    READY_FOR_PICKUP = "READY_FOR_PICKUP"
    DISPENSED = "DISPENSED"
    COLLECTED = "COLLECTED"
    NOT_COLLECTED = "NOT_COLLECTED"
    AMBIGUOUS_PICKUP = "AMBIGUOUS_PICKUP"
    BLOCKED = "BLOCKED"
    FAILED = "FAILED"
    MISSED = "MISSED"
    CANCELLED = "CANCELLED"
    NEEDS_REVIEW = "NEEDS_REVIEW"


class PositionLHandoffState(StrEnum):
    EMPTY = "EMPTY"
    FULLY_PRESENT = "FULLY_PRESENT"
    UNSAFE_PARTIAL = "UNSAFE_PARTIAL"
    UNKNOWN = "UNKNOWN"


class InspectionOutcome(StrEnum):
    MATCH = "MATCH"
    MISMATCH = "MISMATCH"
    AMBIGUOUS = "AMBIGUOUS"
    UNKNOWN = "UNKNOWN"


class PreGateConfirmationState(StrEnum):
    PENDING = "PENDING"
    CONFIRMED = "CONFIRMED"
    REJECTED = "REJECTED"
    TIMED_OUT = "TIMED_OUT"
    ABORTED = "ABORTED"


class PickupEvidenceSource(StrEnum):
    CAREGIVER_ASSERTED = "CAREGIVER_ASSERTED"
    SENSED = "SENSED"
    PRESUMED = "PRESUMED"


class PickupOutcome(StrEnum):
    COLLECTED = "COLLECTED"
    NOT_COLLECTED = "NOT_COLLECTED"
    AMBIGUOUS = "AMBIGUOUS"


class AlertSeverity(StrEnum):
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class AlertState(StrEnum):
    ACTIVE = "ACTIVE"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    RESOLVED = "RESOLVED"


# Historical aliases only. New production code must use the canonical names above.
CompartmentLifecycle = ContainerLifecycle
StationLHandoffState = PositionLHandoffState
