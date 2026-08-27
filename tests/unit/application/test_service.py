"""Tests for the technology-independent M1 application service."""

from datetime import date, time
from pathlib import Path

from medicine_dispenser.application import MedicineDispenserService
from medicine_dispenser.domain.models import (
    CarouselPose,
    CarrierPosition,
    CompartmentPlacement,
    RemovableCompartment,
)
from medicine_dispenser.persistence import Database, SqliteUnitOfWork


def _service(database_path: Path) -> MedicineDispenserService:
    database = Database(database_path)
    database.initialize()
    return MedicineDispenserService(lambda: SqliteUnitOfWork(database))


def test_carousel_query_always_returns_twelve_positions(tmp_path: Path) -> None:
    service = _service(tmp_path / "application.db")

    carousel = service.carousel()

    assert len(carousel.positions) == 12
    assert carousel.installed_count == 0
    assert carousel.slot_at_position_l == 1
    assert carousel.slot_at_position_a == 2


def test_carousel_query_combines_pose_and_placements(tmp_path: Path) -> None:
    database = Database(tmp_path / "application.db")
    database.initialize()
    with SqliteUnitOfWork(database) as uow:
        uow.compartments.save(RemovableCompartment("C-17"))
        uow.placements.save(CompartmentPlacement("C-17", CarrierPosition(7)))
        uow.carousel.save(CarouselPose(CarrierPosition(7)))
        uow.commit()

    service = MedicineDispenserService(lambda: SqliteUnitOfWork(database))
    carousel = service.carousel()

    position_seven = next(item for item in carousel.positions if item.position == 7)
    assert carousel.slot_at_position_l == 7
    assert carousel.slot_at_position_a == 8
    assert position_seven.container_id == "C-17"
    assert position_seven.station == "L"


def test_grouping_decision_is_persisted_as_product_data(tmp_path: Path) -> None:
    database = Database(tmp_path / "medicine_dispenser.db")
    database.initialize()
    service = MedicineDispenserService(lambda: SqliteUnitOfWork(database))

    service.create_patient(patient_id=1, display_name="Patient", timezone="UTC", active=True)
    service.create_medication(
        medication_id=1,
        name="Med A",
        strength=None,
        description=None,
        active=True,
    )
    service.create_schedule(
        schedule_id=1,
        patient_id=1,
        medication_id=1,
        quantity=1,
        time_of_day=time(8, 0),
        recurrence_rule="DAILY",
        start_date=date(2026, 8, 25),
        timezone="UTC",
        end_date=None,
        active=True,
    )

    created = service.create_grouping_decision(
        grouping_decision_id=1,
        patient_id=1,
        schedule_ids=(1,),
        grouping_key="morning",
        mode="TOGETHER",
        effective_from=date(2026, 8, 25),
    )

    assert created.mode == "TOGETHER"
    assert service.list_grouping_decisions() == (created,)
