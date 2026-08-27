"""Medication schedule model."""

from dataclasses import dataclass
from datetime import date, time
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from medicine_dispenser.domain.errors import DomainValidationError
from medicine_dispenser.domain.models._validation import require_non_empty, require_positive


@dataclass(frozen=True, slots=True)
class Schedule:
    """Recurring/one-time schedule definition, separate from a concrete dose occurrence."""

    schedule_id: int
    patient_id: int
    medication_id: int
    quantity: int
    time_of_day: time
    recurrence_rule: str
    start_date: date
    timezone: str
    end_date: date | None = None
    prescription_id: int | None = None
    active: bool = True

    def __post_init__(self) -> None:
        require_positive(self.schedule_id, "schedule_id")
        require_positive(self.patient_id, "patient_id")
        require_positive(self.medication_id, "medication_id")
        require_positive(self.quantity, "quantity")
        if self.prescription_id is not None:
            require_positive(self.prescription_id, "prescription_id")
        object.__setattr__(
            self,
            "recurrence_rule",
            require_non_empty(self.recurrence_rule, "recurrence_rule"),
        )
        timezone = require_non_empty(self.timezone, "timezone")
        try:
            ZoneInfo(timezone)
        except ZoneInfoNotFoundError as error:
            raise DomainValidationError(f"Unknown timezone: {timezone}") from error
        object.__setattr__(self, "timezone", timezone)

        if self.end_date is not None and self.end_date < self.start_date:
            raise DomainValidationError("end_date must not be before start_date.")
