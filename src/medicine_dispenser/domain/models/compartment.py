"""Historical import shim. New production code must import Container."""

from medicine_dispenser.domain.models.container import Container

RemovableCompartment = Container
__all__ = ["RemovableCompartment"]
