"""Integration tests for simulator controls, SQLite, and application coordination."""

from pathlib import Path

from medicine_dispenser.adapters.device import SimulatedDeviceAdapter
from medicine_dispenser.application import SimulatorDevelopmentService
from medicine_dispenser.persistence import Database, SqliteUnitOfWork


def _service(tmp_path: Path) -> tuple[SimulatorDevelopmentService, Database]:
    database = Database(tmp_path / "simulator.db")
    database.initialize()
    device = SimulatedDeviceAdapter()
    service = SimulatorDevelopmentService(
        unit_of_work_factory=lambda: SqliteUnitOfWork(database),
        device=device,
        controls=device,
    )
    service.initialize_from_persistence()
    return service, database


def test_simulator_insert_move_remove_round_trip_persists_to_sqlite(tmp_path: Path) -> None:
    service, database = _service(tmp_path)

    homed = service.home()
    assert homed.state == "READY"
    assert homed.station_l_position == 12

    inserted = service.insert_compartment("C-1")
    assert inserted.station_l_compartment_id == "C-1"
    assert inserted.station_l_state == "FULLY_PRESENT"

    moved = service.move(position=12, station="A")
    assert moved.position_at_station_a == 12
    assert moved.station_l_compartment_id is None

    returned_to_l = service.move(position=12, station="L")
    assert returned_to_l.station_l_compartment_id == "C-1"

    removed = service.remove_compartment()
    assert removed.station_l_compartment_id is None
    assert removed.station_l_state == "EMPTY"

    with SqliteUnitOfWork(database) as uow:
        assert uow.placements.get_for_compartment("C-1") is None
        compartment = uow.compartments.get("C-1")
        assert compartment is not None
        assert compartment.lifecycle.value == "REMOVED"
