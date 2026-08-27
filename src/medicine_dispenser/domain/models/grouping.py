"""Persisted caregiver dispense-grouping decisions."""

from dataclasses import dataclass
from datetime import date

from medicine_dispenser.domain.enums import DispenseGroupingMode
from medicine_dispenser.domain.models._validation import require_non_empty, require_positive


@dataclass(frozen=True, slots=True)
class DispenseGroupingDecision:
    grouping_decision_id: int
    patient_id: int
    schedule_ids: tuple[int, ...]
    grouping_key: str
    mode: DispenseGroupingMode
    effective_from: date
    active: bool = True

    def __post_init__(self) -> None:
        require_positive(self.grouping_decision_id, "grouping_decision_id")
        require_positive(self.patient_id, "patient_id")
        if not self.schedule_ids:
            raise ValueError("schedule_ids must contain at least one schedule")
        normalized = tuple(sorted(set(self.schedule_ids)))
        if any(value <= 0 for value in normalized):
            raise ValueError("schedule_ids must contain positive IDs")
        object.__setattr__(self, "schedule_ids", normalized)
        object.__setattr__(
            self,
            "grouping_key",
            require_non_empty(self.grouping_key, "grouping_key"),
        )
