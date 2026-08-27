"""Read-model/domain representation of one physical dispense event."""

from dataclasses import dataclass
from datetime import datetime

from medicine_dispenser.domain.models._validation import require_positive, require_timezone_aware


@dataclass(frozen=True, slots=True)
class DispenseItem:
    medication_id: int
    quantity: int

    def __post_init__(self) -> None:
        require_positive(self.medication_id, "medication_id")
        require_positive(self.quantity, "quantity")


@dataclass(frozen=True, slots=True)
class DeviceDispenseEvent:
    event_key: str
    due_at: datetime
    scheduled_dose_ids: tuple[int, ...]
    items: tuple[DispenseItem, ...]

    def __post_init__(self) -> None:
        require_timezone_aware(self.due_at, "due_at")
        if not self.scheduled_dose_ids:
            raise ValueError("scheduled_dose_ids must not be empty")
        if not self.items:
            raise ValueError("items must not be empty")
