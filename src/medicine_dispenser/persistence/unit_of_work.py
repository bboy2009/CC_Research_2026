"""SQLite Unit of Work with one connection and one transaction per workflow."""

import sqlite3
from types import TracebackType
from typing import Self

from medicine_dispenser.persistence.database import Database
from medicine_dispenser.persistence.repositories import (
    CarouselRepository,
    ContainerMedicationRepository,
    ContainerRepository,
    DispenseGroupingDecisionRepository,
    DoseAssignmentRepository,
    EventRepository,
    MedicationRepository,
    PatientRepository,
    PlacementRepository,
    PreGateConfirmationRepository,
    PreparationPlanRepository,
    PrescriptionRepository,
    ScheduledDoseRepository,
    ScheduleRepository,
)


class SqliteUnitOfWork:
    """Own the SQLite connection and atomic transaction for one workflow."""

    def __init__(self, database: Database) -> None:
        self._database = database
        self._connection: sqlite3.Connection | None = None
        self._completed = False

    def __enter__(self) -> Self:
        if self._connection is not None:
            raise RuntimeError("Unit of Work is already active.")
        self._connection = self._database.connect()
        self._connection.execute("BEGIN")
        self._completed = False
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        connection = self._connection
        if connection is None:
            return
        try:
            if not self._completed and connection.in_transaction:
                connection.rollback()
        finally:
            connection.close()
            self._connection = None
            self._completed = False

    @property
    def _active_connection(self) -> sqlite3.Connection:
        if self._connection is None:
            raise RuntimeError("Unit of Work is not active.")
        if self._completed:
            raise RuntimeError("Unit of Work transaction has already completed.")
        return self._connection

    @property
    def patients(self) -> PatientRepository:
        return PatientRepository(self._active_connection)

    @property
    def medications(self) -> MedicationRepository:
        return MedicationRepository(self._active_connection)

    @property
    def prescriptions(self) -> PrescriptionRepository:
        return PrescriptionRepository(self._active_connection)

    @property
    def schedules(self) -> ScheduleRepository:
        return ScheduleRepository(self._active_connection)

    @property
    def grouping_decisions(self) -> DispenseGroupingDecisionRepository:
        return DispenseGroupingDecisionRepository(self._active_connection)

    @property
    def pre_gate_confirmations(self) -> PreGateConfirmationRepository:
        return PreGateConfirmationRepository(self._active_connection)

    @property
    def scheduled_doses(self) -> ScheduledDoseRepository:
        return ScheduledDoseRepository(self._active_connection)

    @property
    def dose_assignments(self) -> DoseAssignmentRepository:
        return DoseAssignmentRepository(self._active_connection)

    @property
    def preparation_plans(self) -> PreparationPlanRepository:
        return PreparationPlanRepository(self._active_connection)

    @property
    def containers(self) -> ContainerRepository:
        return ContainerRepository(self._active_connection)

    @property
    def container_medications(self) -> ContainerMedicationRepository:
        return ContainerMedicationRepository(self._active_connection)

    # Historical M0-M6 compatibility properties. New code uses containers/container_medications.
    @property
    def compartments(self) -> ContainerRepository:
        return self.containers

    @property
    def compartment_medications(self) -> ContainerMedicationRepository:
        return self.container_medications

    @property
    def placements(self) -> PlacementRepository:
        return PlacementRepository(self._active_connection)

    @property
    def carousel(self) -> CarouselRepository:
        return CarouselRepository(self._active_connection)

    @property
    def events(self) -> EventRepository:
        return EventRepository(self._active_connection)

    def commit(self) -> None:
        connection = self._active_connection
        connection.commit()
        self._completed = True

    def rollback(self) -> None:
        connection = self._active_connection
        connection.rollback()
        self._completed = True
