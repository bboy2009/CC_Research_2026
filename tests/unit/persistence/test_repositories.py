"""Round-trip tests for primary M1B repositories."""

from datetime import date, time
from pathlib import Path

from medicine_dispenser.domain.models import (
    CarouselPose,
    CarrierPosition,
    CompartmentPlacement,
    Medication,
    Patient,
    RemovableCompartment,
    Schedule,
)
from medicine_dispenser.persistence import Database, SqliteUnitOfWork


def test_core_domain_objects_round_trip_through_repositories(tmp_path: Path) -> None:
    database = Database(tmp_path / "medicine_dispenser.db")
    database.initialize()

    patient = Patient(1, "Patient One", "UTC")
    medication = Medication(1, "Medication A", strength="10 mg")
    schedule = Schedule(
        schedule_id=1,
        patient_id=1,
        medication_id=1,
        quantity=2,
        time_of_day=time(8, 30),
        recurrence_rule="DAILY",
        start_date=date(2026, 8, 17),
        timezone="UTC",
    )
    compartment = RemovableCompartment("C-25")
    placement = CompartmentPlacement("C-25", CarrierPosition(7))
    pose = CarouselPose(CarrierPosition(3))

    with SqliteUnitOfWork(database) as uow:
        uow.patients.save(patient)
        uow.medications.save(medication)
        uow.schedules.save(schedule)
        uow.compartments.save(compartment)
        uow.placements.save(placement)
        uow.carousel.save(pose)
        uow.commit()

    with SqliteUnitOfWork(database) as uow:
        assert uow.patients.get(1) == patient
        assert uow.medications.get(1) == medication
        assert uow.schedules.get(1) == schedule
        assert uow.compartments.get("c-25") == compartment
        assert uow.placements.get_for_compartment("C-25") == placement
        assert uow.carousel.get() == pose
