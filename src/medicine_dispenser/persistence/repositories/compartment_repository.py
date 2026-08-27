"""Historical import shim for the pre-M6.5 CompartmentRepository name.

New production code must use ContainerRepository.
"""

from medicine_dispenser.persistence.repositories.container_repository import ContainerRepository

CompartmentRepository = ContainerRepository

__all__ = ["CompartmentRepository"]
