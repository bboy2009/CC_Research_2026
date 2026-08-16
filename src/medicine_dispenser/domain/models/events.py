"""Auditable product event models used by later application workflows."""

from dataclasses import dataclass, field
from datetime import datetime

from medicine_dispenser.domain.enums import (
    AlertSeverity,
    AlertState,
    InspectionOutcome,
    PickupOutcome,
    Station,
)
from medicine_dispenser.domain.errors import DomainValidationError
from medicine_dispenser.domain.models._validation import (
    require_non_empty,
    require_positive,
    require_timezone_aware,
)
from medicine_dispenser.domain.models.compartment import RemovableCompartment


@dataclass(frozen=True, slots=True)
class InspectionEvent:
    """Medication/compartment inspection evidence at a fixed station."""

    inspection_event_id: int
    compartment_id: str
    station: Station
    outcome: InspectionOutcome
    occurred_at: datetime
    scheduled_dose_id: int | None = None
    evidence_reference: str | None = None

    def __post_init__(self) -> None:
        require_positive(self.inspection_event_id, "inspection_event_id")
        object.__setattr__(self, "compartment_id", RemovableCompartment(self.compartment_id).c_id)
        require_timezone_aware(self.occurred_at, "occurred_at")
        if self.scheduled_dose_id is not None:
            require_positive(self.scheduled_dose_id, "scheduled_dose_id")


@dataclass(frozen=True, slots=True)
class PresentationEvent:
    """Record that a compartment was presented at Station L for pickup."""

    presentation_event_id: int
    scheduled_dose_id: int
    compartment_id: str
    occurred_at: datetime
    station: Station = Station.L

    def __post_init__(self) -> None:
        require_positive(self.presentation_event_id, "presentation_event_id")
        require_positive(self.scheduled_dose_id, "scheduled_dose_id")
        object.__setattr__(self, "compartment_id", RemovableCompartment(self.compartment_id).c_id)
        require_timezone_aware(self.occurred_at, "occurred_at")
        if self.station is not Station.L:
            raise DomainValidationError("PresentationEvent must occur at Station L.")


@dataclass(frozen=True, slots=True)
class PickupEvent:
    """Record the evaluated evidence for presented-compartment pickup."""

    pickup_event_id: int
    scheduled_dose_id: int
    compartment_id: str
    outcome: PickupOutcome
    occurred_at: datetime

    def __post_init__(self) -> None:
        require_positive(self.pickup_event_id, "pickup_event_id")
        require_positive(self.scheduled_dose_id, "scheduled_dose_id")
        object.__setattr__(self, "compartment_id", RemovableCompartment(self.compartment_id).c_id)
        require_timezone_aware(self.occurred_at, "occurred_at")


@dataclass(frozen=True, slots=True)
class Alert:
    """Product alert exposed to a local/remote user interface."""

    alert_id: int
    alert_type: str
    severity: AlertSeverity
    message: str
    created_at: datetime
    state: AlertState = AlertState.ACTIVE

    def __post_init__(self) -> None:
        require_positive(self.alert_id, "alert_id")
        object.__setattr__(self, "alert_type", require_non_empty(self.alert_type, "alert_type"))
        object.__setattr__(self, "message", require_non_empty(self.message, "message"))
        require_timezone_aware(self.created_at, "created_at")


@dataclass(frozen=True, slots=True)
class SystemEvent:
    """General auditable application/device event."""

    system_event_id: int
    event_type: str
    occurred_at: datetime
    details: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        require_positive(self.system_event_id, "system_event_id")
        object.__setattr__(self, "event_type", require_non_empty(self.event_type, "event_type"))
        require_timezone_aware(self.occurred_at, "occurred_at")
