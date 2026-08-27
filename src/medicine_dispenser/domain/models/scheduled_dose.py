"""Concrete scheduled-dose occurrence and physical assignment models."""

from dataclasses import dataclass
from datetime import datetime

from medicine_dispenser.domain.enums import ScheduledDoseState
from medicine_dispenser.domain.models._validation import require_positive, require_timezone_aware
from medicine_dispenser.domain.models.actor import SYSTEM_ACTOR, ActorContext
from medicine_dispenser.domain.models.container import Container


@dataclass(frozen=True, slots=True)
class ScheduledDose:
    scheduled_dose_id: int
    schedule_id: int
    due_at: datetime
    state: ScheduledDoseState = ScheduledDoseState.SCHEDULED

    def __post_init__(self) -> None:
        require_positive(self.scheduled_dose_id, "scheduled_dose_id")
        require_positive(self.schedule_id, "schedule_id")
        require_timezone_aware(self.due_at, "due_at")


@dataclass(frozen=True, slots=True)
class DoseAssignment:
    assignment_id: int
    scheduled_dose_id: int
    container_id: str
    actor: ActorContext = SYSTEM_ACTOR
    assignment_source: str = "NORMAL"

    def __post_init__(self) -> None:
        require_positive(self.assignment_id, "assignment_id")
        require_positive(self.scheduled_dose_id, "scheduled_dose_id")
        object.__setattr__(self, "container_id", Container(self.container_id).c_id)
        object.__setattr__(
            self,
            "assignment_source",
            self.assignment_source.strip().upper() or "NORMAL",
        )
