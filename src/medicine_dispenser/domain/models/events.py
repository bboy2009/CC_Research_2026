"""Auditable product event models used by application workflows."""

from dataclasses import dataclass, field
from datetime import datetime

from medicine_dispenser.domain.enums import (
    AlertSeverity,
    AlertState,
    BasePosition,
    IdentityProvenance,
    InspectionAuthorizationSource,
    InspectionOutcome,
    PickupEvidenceSource,
    PickupOutcome,
)
from medicine_dispenser.domain.errors import DomainValidationError
from medicine_dispenser.domain.models._validation import (
    require_non_empty,
    require_positive,
    require_timezone_aware,
)
from medicine_dispenser.domain.models.actor import SYSTEM_ACTOR, ActorContext
from medicine_dispenser.domain.models.container import Container


@dataclass(frozen=True, slots=True)
class InspectionEvent:
    inspection_event_id: int
    container_id: str
    base_position: BasePosition
    outcome: InspectionOutcome
    occurred_at: datetime
    scheduled_dose_id: int | None = None
    evidence_reference: str | None = None
    advisory_outcome: InspectionOutcome | None = None
    authorization_source: InspectionAuthorizationSource = (
        InspectionAuthorizationSource.HUMAN_CONFIRMED
    )
    identity_provenance: IdentityProvenance = IdentityProvenance.ASSERTED
    actor: ActorContext = SYSTEM_ACTOR

    def __post_init__(self) -> None:
        require_positive(self.inspection_event_id, "inspection_event_id")
        object.__setattr__(self, "container_id", Container(self.container_id).c_id)
        require_timezone_aware(self.occurred_at, "occurred_at")
        if self.scheduled_dose_id is not None:
            require_positive(self.scheduled_dose_id, "scheduled_dose_id")

    @property
    def station(self) -> BasePosition:  # historical compatibility
        return self.base_position


@dataclass(frozen=True, slots=True)
class PresentationEvent:
    presentation_event_id: int
    scheduled_dose_id: int
    container_id: str
    occurred_at: datetime
    base_position: BasePosition = BasePosition.L

    def __post_init__(self) -> None:
        require_positive(self.presentation_event_id, "presentation_event_id")
        require_positive(self.scheduled_dose_id, "scheduled_dose_id")
        object.__setattr__(self, "container_id", Container(self.container_id).c_id)
        require_timezone_aware(self.occurred_at, "occurred_at")
        if self.base_position is not BasePosition.L:
            raise DomainValidationError("PresentationEvent must occur at Base Position L.")

    @property
    def station(self) -> BasePosition:  # historical compatibility
        return self.base_position


@dataclass(frozen=True, slots=True)
class PickupEvent:
    pickup_event_id: int
    scheduled_dose_id: int
    container_id: str
    outcome: PickupOutcome
    occurred_at: datetime
    evidence_source: PickupEvidenceSource = PickupEvidenceSource.CAREGIVER_ASSERTED
    actor: ActorContext = SYSTEM_ACTOR

    def __post_init__(self) -> None:
        require_positive(self.pickup_event_id, "pickup_event_id")
        require_positive(self.scheduled_dose_id, "scheduled_dose_id")
        object.__setattr__(self, "container_id", Container(self.container_id).c_id)
        require_timezone_aware(self.occurred_at, "occurred_at")


@dataclass(frozen=True, slots=True)
class Alert:
    alert_id: int
    alert_type: str
    severity: AlertSeverity
    message: str
    created_at: datetime
    state: AlertState = AlertState.ACTIVE
    actor: ActorContext = SYSTEM_ACTOR
    related_event_key: str | None = None
    impact: str | None = None
    reason: str | None = None
    device_action: str | None = None
    user_action: str | None = None
    recovery_target: str | None = None

    def __post_init__(self) -> None:
        require_positive(self.alert_id, "alert_id")
        object.__setattr__(self, "alert_type", require_non_empty(self.alert_type, "alert_type"))
        object.__setattr__(self, "message", require_non_empty(self.message, "message"))
        require_timezone_aware(self.created_at, "created_at")


@dataclass(frozen=True, slots=True)
class SystemEvent:
    system_event_id: int
    event_type: str
    occurred_at: datetime
    details: dict[str, str] = field(default_factory=dict)
    actor: ActorContext = SYSTEM_ACTOR

    def __post_init__(self) -> None:
        require_positive(self.system_event_id, "system_event_id")
        object.__setattr__(self, "event_type", require_non_empty(self.event_type, "event_type"))
        require_timezone_aware(self.occurred_at, "occurred_at")
