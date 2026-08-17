"""Medication and loaded-compartment content models."""

from dataclasses import dataclass

from medicine_dispenser.domain.models._validation import require_non_empty, require_positive


@dataclass(frozen=True, slots=True)
class Medication:
    """Medication definition used by schedules and expected compartment contents."""

    medication_id: int
    name: str
    strength: str | None = None
    description: str | None = None
    active: bool = True

    def __post_init__(self) -> None:
        require_positive(self.medication_id, "medication_id")
        object.__setattr__(self, "name", require_non_empty(self.name, "name"))


@dataclass(frozen=True, slots=True)
class CompartmentMedication:
    """Expected medication quantity physically loaded into a compartment."""

    compartment_id: str
    medication_id: int
    quantity: int

    def __post_init__(self) -> None:
        from medicine_dispenser.domain.models.compartment import RemovableCompartment

        object.__setattr__(self, "compartment_id", RemovableCompartment(self.compartment_id).c_id)
        require_positive(self.medication_id, "medication_id")
        require_positive(self.quantity, "quantity")
