"""M4 deterministic clock and scheduled-dose generation tests."""

from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path

from medicine_dispenser.adapters.clock import SimulatedClock
from medicine_dispenser.application import SchedulingService
from medicine_dispenser.domain.models import Medication, Patient, Schedule
from medicine_dispenser.persistence import Database, SqliteUnitOfWork


def test_clock_advance_generates_due_occurrence_once(tmp_path: Path) -> None:
    database = Database(tmp_path / "scheduling.db")
    database.initialize()

    def factory() -> SqliteUnitOfWork:
        return SqliteUnitOfWork(database)

    with factory() as uow:
        uow.patients.save(Patient(1, "Patient", "Asia/Jakarta"))
        uow.medications.save(Medication(1, "Medicine A"))
        uow.schedules.save(
            Schedule(
                schedule_id=1,
                patient_id=1,
                medication_id=1,
                quantity=1,
                time_of_day=time(8, 0),
                recurrence_rule="DAILY",
                start_date=date(2026, 8, 18),
                timezone="Asia/Jakarta",
            )
        )
        uow.commit()

    clock = SimulatedClock(datetime(2026, 8, 18, 0, 50, tzinfo=UTC))
    scheduling = SchedulingService(factory, clock)

    assert scheduling.generate_due_occurrences().created_dose_ids == ()

    clock.advance(timedelta(minutes=10))
    first = scheduling.generate_due_occurrences()
    second = scheduling.generate_due_occurrences()

    assert first.created_dose_ids == (1,)
    assert second.created_dose_ids == ()

    with factory() as uow:
        doses = tuple(uow.scheduled_doses.list_all())

    assert len(doses) == 1
    assert doses[0].due_at == datetime(2026, 8, 18, 1, 0, tzinfo=UTC)
