"""Historical import shim for the pre-M6.5 CompartmentMedicationRepository name.

New production code must use ContainerMedicationRepository.
"""

from medicine_dispenser.persistence.repositories.container_medication_repository import (
    ContainerMedicationRepository,
)

CompartmentMedicationRepository = ContainerMedicationRepository

__all__ = ["CompartmentMedicationRepository"]
