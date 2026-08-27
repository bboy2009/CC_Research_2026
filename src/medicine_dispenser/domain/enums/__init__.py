"""Central enumerations for the Medicine Dispenser domain."""

from medicine_dispenser.domain.enums.base_position import (
    HANDOFF_POSITION,
    INSPECTION_POSITION,
    BasePosition,
)
from medicine_dispenser.domain.enums.states import (
    AlertSeverity,
    AlertState,
    ContainerAssignmentState,
    ContainerContentValidity,
    ContainerLifecycle,
    ContainerPlacementTrust,
    DispenseGroupingMode,
    IdentityProvenance,
    InspectionAuthorizationSource,
    InspectionOutcome,
    PickupEvidenceSource,
    PickupOutcome,
    PositionLHandoffState,
    PreGateConfirmationState,
    ScheduledDoseState,
    StorageAcceptanceOutcome,
    StorageMatchMode,
)

# Historical compatibility imports. Do not use in new production code.
CompartmentLifecycle = ContainerLifecycle
StationLHandoffState = PositionLHandoffState
Station = BasePosition
INSPECTION_STATION = INSPECTION_POSITION
HANDOFF_STATION = HANDOFF_POSITION

__all__ = [
    "AlertSeverity",
    "AlertState",
    "BasePosition",
    "ContainerAssignmentState",
    "ContainerContentValidity",
    "ContainerLifecycle",
    "ContainerPlacementTrust",
    "DispenseGroupingMode",
    "HANDOFF_POSITION",
    "IdentityProvenance",
    "INSPECTION_POSITION",
    "InspectionAuthorizationSource",
    "InspectionOutcome",
    "PickupEvidenceSource",
    "PickupOutcome",
    "PositionLHandoffState",
    "PreGateConfirmationState",
    "ScheduledDoseState",
    "StorageAcceptanceOutcome",
    "StorageMatchMode",
    # Historical compatibility exports.
    "CompartmentLifecycle",
    "HANDOFF_STATION",
    "INSPECTION_STATION",
    "Station",
    "StationLHandoffState",
]
