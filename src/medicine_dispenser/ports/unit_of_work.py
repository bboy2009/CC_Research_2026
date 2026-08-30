"""Unit-of-Work port for atomic application workflow persistence."""

from types import TracebackType
from typing import Protocol, Self

from medicine_dispenser.ports.repositories import (
    CarouselRepositoryPort,
    ContainerMedicationRepositoryPort,
    ContainerRepositoryPort,
    DispenseGroupingDecisionRepositoryPort,
    DoseAssignmentRepositoryPort,
    EventRepositoryPort,
    MedicationRepositoryPort,
    PatientRepositoryPort,
    PlacementRepositoryPort,
    PreGateConfirmationRepositoryPort,
    PreparationPlanRepositoryPort,
    PrescriptionRepositoryPort,
    ScheduledDoseRepositoryPort,
    ScheduleRepositoryPort,
)


class UnitOfWork(Protocol):
    @property
    def patients(self) -> PatientRepositoryPort: ...

    @property
    def medications(self) -> MedicationRepositoryPort: ...

    @property
    def prescriptions(self) -> PrescriptionRepositoryPort: ...

    @property
    def schedules(self) -> ScheduleRepositoryPort: ...

    @property
    def grouping_decisions(self) -> DispenseGroupingDecisionRepositoryPort: ...

    @property
    def pre_gate_confirmations(self) -> PreGateConfirmationRepositoryPort: ...

    @property
    def scheduled_doses(self) -> ScheduledDoseRepositoryPort: ...

    @property
    def dose_assignments(self) -> DoseAssignmentRepositoryPort: ...

    @property
    def preparation_plans(self) -> PreparationPlanRepositoryPort: ...

    @property
    def containers(self) -> ContainerRepositoryPort: ...

    @property
    def container_medications(self) -> ContainerMedicationRepositoryPort: ...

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
