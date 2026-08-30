"""Persisted caregiver preparation intent for one future dispense event."""

from dataclasses import dataclass
from datetime import datetime

from medicine_dispenser.domain.models._validation import (
    require_non_empty,
    require_positive,
    require_timezone_aware,
)
from medicine_dispenser.domain.models.container import Container


@dataclass(frozen=True, slots=True)
class ContainerPreparationPlan:
    """One preparation plan keyed to a deterministic DeviceDispenseEvent."""

    preparation_id: int
    event_key: str
    due_at: datetime
    container_id: str | None = None
    active: bool = True

    def __post_init__(self) -> None:
        require_positive(self.preparation_id, "preparation_id")
        object.__setattr__(self, "event_key", require_non_empty(self.event_key, "event_key"))
        require_timezone_aware(self.due_at, "due_at")
        if self.container_id is not None:
            object.__setattr__(self, "container_id", Container(self.container_id).container_id)


@dataclass(frozen=True, slots=True)
class ContainerPreparationItem:
    """Caregiver-confirmed medication quantity for one preparation plan."""

    preparation_id: int
    medication_id: int
    quantity: int

    def __post_init__(self) -> None:
        require_positive(self.preparation_id, "preparation_id")
        require_positive(self.medication_id, "medication_id")
        require_positive(self.quantity, "quantity")
