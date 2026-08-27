"""Persisted pre-gate human confirmation for Base-Position-A dispensing."""

from dataclasses import dataclass
from datetime import datetime

from medicine_dispenser.domain.enums import PreGateConfirmationState
from medicine_dispenser.domain.models._validation import (
    require_non_empty,
    require_positive,
    require_timezone_aware,
)
from medicine_dispenser.domain.models.actor import SYSTEM_ACTOR, ActorContext
from medicine_dispenser.domain.models.container import Container


@dataclass(frozen=True, slots=True)
class PreGateDispenseConfirmation:
    confirmation_id: int
    event_key: str
    scheduled_dose_ids: tuple[int, ...]
    container_id: str
    requested_at: datetime
    expires_at: datetime
    state: PreGateConfirmationState = PreGateConfirmationState.PENDING
    actor: ActorContext = SYSTEM_ACTOR
    decided_at: datetime | None = None
    evidence_reference: str | None = None
    advisory_decision: str | None = None
    override_acknowledged: bool = False

    def __post_init__(self) -> None:
        require_positive(self.confirmation_id, "confirmation_id")
        object.__setattr__(self, "event_key", require_non_empty(self.event_key, "event_key"))
        if not self.scheduled_dose_ids:
            raise ValueError("scheduled_dose_ids must not be empty")
        for dose_id in self.scheduled_dose_ids:
            require_positive(dose_id, "scheduled_dose_id")
        object.__setattr__(self, "container_id", Container(self.container_id).c_id)
        require_timezone_aware(self.requested_at, "requested_at")
        require_timezone_aware(self.expires_at, "expires_at")
        if self.expires_at <= self.requested_at:
            raise ValueError("expires_at must be after requested_at")
        if self.decided_at is not None:
            require_timezone_aware(self.decided_at, "decided_at")
