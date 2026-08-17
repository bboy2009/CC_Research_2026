"""Unit-of-Work port for atomic application workflow persistence."""

from types import TracebackType
from typing import Protocol, Self

from medicine_dispenser.ports.repositories import (
    CarouselRepositoryPort,
    CompartmentMedicationRepositoryPort,
    CompartmentRepositoryPort,
    DoseAssignmentRepositoryPort,
    EventRepositoryPort,
    MedicationRepositoryPort,
    PatientRepositoryPort,
    PlacementRepositoryPort,
    ScheduledDoseRepositoryPort,
    ScheduleRepositoryPort,
)


class UnitOfWork(Protocol):
    @property
    def patients(self) -> PatientRepositoryPort: ...

    @property
    def medications(self) -> MedicationRepositoryPort: ...

    @property
    def schedules(self) -> ScheduleRepositoryPort: ...

    @property
    def scheduled_doses(self) -> ScheduledDoseRepositoryPort: ...

    @property
    def dose_assignments(self) -> DoseAssignmentRepositoryPort: ...

    @property
    def compartments(self) -> CompartmentRepositoryPort: ...

    @property
    def compartment_medications(self) -> CompartmentMedicationRepositoryPort: ...

    @property
    def placements(self) -> PlacementRepositoryPort: ...

    @property
    def carousel(self) -> CarouselRepositoryPort: ...

    @property
    def events(self) -> EventRepositoryPort: ...

    def commit(self) -> None: ...

    def rollback(self) -> None: ...

    def __enter__(self) -> Self: ...

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None: ...
