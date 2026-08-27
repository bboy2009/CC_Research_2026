"""Backward-compatibility aliases. New production code uses ContainerPlacement."""

from medicine_dispenser.domain.models.container_placement import (
    ContainerPlacement,
    validate_container_placements,
)

ContainerPlacement = ContainerPlacement
validate_placements = validate_container_placements
__all__ = ["ContainerPlacement", "validate_placements"]
