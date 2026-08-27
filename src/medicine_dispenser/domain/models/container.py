"""Removable Container domain model."""

from dataclasses import dataclass

from medicine_dispenser.domain.enums import (
    ContainerContentValidity,
    ContainerLifecycle,
    StorageAcceptanceOutcome,
)
from medicine_dispenser.domain.errors import DomainValidationError
from medicine_dispenser.domain.models._validation import require_non_empty


@dataclass(frozen=True, slots=True)
class Container:
    """Physical removable Container; identity is independent of Carrier Slot and Base Position."""

    container_id: str
    lifecycle: ContainerLifecycle = ContainerLifecycle.AVAILABLE_EMPTY
    active: bool = True
    content_validity: ContainerContentValidity = ContainerContentValidity.UNKNOWN
    storage_outcome: StorageAcceptanceOutcome | None = None
    storage_reason: str | None = None

    def __post_init__(self) -> None:
        cleaned = require_non_empty(self.container_id, "container_id").upper()
        if not cleaned.startswith("C-") or not cleaned[2:].isdigit() or int(cleaned[2:]) <= 0:
            raise DomainValidationError("container_id must use the form 'C-<positive integer>'.")
        object.__setattr__(self, "container_id", cleaned)

    @property
    def c_id(self) -> str:
        """Compatibility accessor for pre-migration persistence code."""
        return self.container_id
