"""Domain-specific exceptions."""

from medicine_dispenser.domain.errors.validation import (
    DomainValidationError,
    PlacementInvariantError,
)

__all__ = [
    "DomainValidationError",
    "PlacementInvariantError",
]
