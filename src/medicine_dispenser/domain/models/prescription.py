"""Prescription instructions that generate one or more editable schedules."""

from dataclasses import dataclass
from datetime import date

from medicine_dispenser.domain.errors import DomainValidationError
from medicine_dispenser.domain.models._validation import require_non_empty, require_positive

_ALLOWED_FREQUENCIES = {
    "ONCE_DAILY",
    "TWICE_DAILY",
    "THREE_TIMES_DAILY",
    "EVERY_6_HOURS",
    "EVERY_4_HOURS",
    "AS_NEEDED",
}
_ALLOWED_MEAL_RELATIONSHIPS = {"NONE", "BEFORE_MEAL", "AFTER_MEAL"}
_ALLOWED_DURATION_TYPES = {"LIMITED", "LIFETIME"}


@dataclass(frozen=True, slots=True)
class Prescription:
    prescription_id: int
    patient_id: int
    medication_id: int
    dose_quantity: int
    frequency: str
    instructions: str | None
    start_date: date
    timezone: str
    end_date: date | None = None
    safety_policy: str | None = None
    active: bool = True
    meal_relationship: str = "NONE"
    duration_type: str = "LIFETIME"
    course_quantity: int | None = None

    def __post_init__(self) -> None:
        require_positive(self.prescription_id, "prescription_id")
        require_positive(self.patient_id, "patient_id")
        require_positive(self.medication_id, "medication_id")
        require_positive(self.dose_quantity, "dose_quantity")
        frequency = require_non_empty(self.frequency, "frequency").upper()
        object.__setattr__(self, "frequency", frequency)
        object.__setattr__(self, "timezone", require_non_empty(self.timezone, "timezone"))
        meal = require_non_empty(self.meal_relationship, "meal_relationship").upper()
        if meal not in _ALLOWED_MEAL_RELATIONSHIPS:
            raise DomainValidationError(f"Unsupported meal_relationship: {meal}")
        object.__setattr__(self, "meal_relationship", meal)
        duration = require_non_empty(self.duration_type, "duration_type").upper()
        if duration not in _ALLOWED_DURATION_TYPES:
            raise DomainValidationError(f"Unsupported duration_type: {duration}")
        object.__setattr__(self, "duration_type", duration)
        if duration == "LIMITED":
            if self.course_quantity is None:
                raise DomainValidationError(
                    "course_quantity is required for a limited prescription."
                )
            require_positive(self.course_quantity, "course_quantity")
            if self.end_date is None:
                raise DomainValidationError("end_date is required for a limited prescription.")
        elif self.course_quantity is not None or self.end_date is not None:
            raise DomainValidationError(
                "Lifetime prescriptions must not define course_quantity or end_date."
            )
        if self.end_date is not None and self.end_date < self.start_date:
            raise DomainValidationError("end_date must not be before start_date")
