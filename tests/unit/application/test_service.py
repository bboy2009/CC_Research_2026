"""Tests for the technology-independent M1 application service."""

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
    assert carousel.position_at_slot_l == 1
    assert carousel.position_at_station_a == 2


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
    assert carousel.position_at_slot_l == 7
    assert carousel.position_at_station_a == 8
    assert position_seven.compartment_id == "C-17"
    assert position_seven.station == "L"
