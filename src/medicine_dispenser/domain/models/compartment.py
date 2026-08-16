"""Removable compartment domain model."""

from dataclasses import dataclass

from medicine_dispenser.domain.enums import CompartmentLifecycle
from medicine_dispenser.domain.errors import DomainValidationError
from medicine_dispenser.domain.models._validation import require_non_empty


@dataclass(frozen=True, slots=True)
class RemovableCompartment:
    """A physical removable compartment with identity independent of position."""

    c_id: str
    lifecycle: CompartmentLifecycle = CompartmentLifecycle.AVAILABLE_EMPTY
    active: bool = True

    def __post_init__(self) -> None:
        cleaned = require_non_empty(self.c_id, "c_id").upper()
        if not cleaned.startswith("C-") or not cleaned[2:].isdigit() or int(cleaned[2:]) <= 0:
            raise DomainValidationError("c_id must use the form 'C-<positive integer>'.")
        object.__setattr__(self, "c_id", cleaned)
