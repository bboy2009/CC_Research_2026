"""Medication and loaded-Container content models."""

from dataclasses import dataclass

from medicine_dispenser.domain.errors import DomainValidationError
from medicine_dispenser.domain.models._validation import require_non_empty, require_positive

_ALLOWED_STRENGTH_UNITS = {"mg", "mcg", "g", "IU"}


@dataclass(frozen=True, slots=True)
class Medication:
    """Medication definition used by schedules and expected Container contents."""

    medication_id: int
    name: str
    strength: str | None = None
    description: str | None = None
    active: bool = True
    form: str | None = None
    manufacturer: str | None = None
    strength_value: int | None = None
    strength_unit: str | None = None

    def __post_init__(self) -> None:
        require_positive(self.medication_id, "medication_id")
        object.__setattr__(self, "name", require_non_empty(self.name, "name"))
        if self.strength_value is not None:
            require_positive(self.strength_value, "strength_value")
        if self.strength_unit is not None:
            unit = self.strength_unit.strip()
            if unit not in _ALLOWED_STRENGTH_UNITS:
                raise DomainValidationError("strength_unit must be one of mg, mcg, g, or IU.")
            object.__setattr__(self, "strength_unit", unit)
        if (self.strength_value is None) != (self.strength_unit is None):
            raise DomainValidationError(
                "strength_value and strength_unit must either both be supplied or both be omitted."
            )
        if self.manufacturer is not None:
            cleaned = self.manufacturer.strip()
            object.__setattr__(self, "manufacturer", cleaned or None)


@dataclass(frozen=True, slots=True)
class ContainerMedication:
    """Expected medication quantity physically loaded into a Container."""

    container_id: str
    medication_id: int
    quantity: int

    def __post_init__(self) -> None:
        from medicine_dispenser.domain.models.container import Container

        object.__setattr__(self, "container_id", Container(self.container_id).c_id)
        require_positive(self.medication_id, "medication_id")
        require_positive(self.quantity, "quantity")


# Historical alias. New production code uses ContainerMedication.
CompartmentMedication = ContainerMedication
