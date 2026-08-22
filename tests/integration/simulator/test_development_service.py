"""Integration tests for simulator controls, SQLite, and application coordination."""

from pathlib import Path

import pytest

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
        reset_persistent_state=database.reset_application_data,
    )
    service.initialize_from_persistence()
    return service, database


def test_simulator_insert_secure_store_and_eject_round_trip(tmp_path: Path) -> None:
    service, database = _service(tmp_path)

    homed = service.home()
    assert homed.state == "READY"
    assert homed.station_l_position == 1

    inserted = service.insert_compartment("C-1")
    assert inserted.position_at_slot_l == 2
    assert inserted.station_l_compartment_id is None
    assert inserted.station_l_state == "EMPTY"

    with SqliteUnitOfWork(database) as uow:
        placement = uow.placements.get_for_compartment("C-1")
        assert placement is not None
        assert placement.carrier_position.index == 1

    returned_to_l = service.move(position=1, station="L")
    assert returned_to_l.station_l_compartment_id == "C-1"
    assert returned_to_l.station_l_state == "FULLY_PRESENT"

    ejected = service.eject_compartment()
    assert ejected.station_l_compartment_id is None
    assert ejected.station_l_state == "EMPTY"

    with SqliteUnitOfWork(database) as uow:
        assert uow.placements.get_for_compartment("C-1") is None
        compartment = uow.compartments.get("C-1")
        assert compartment is not None
        assert compartment.lifecycle.value == "REMOVED"


def test_reset_all_clears_data_and_returns_empty_home(tmp_path: Path) -> None:
    service, database = _service(tmp_path)
    service.home()
    service.insert_compartment("C-1")

    reset = service.reset_all()

    assert reset.state == "READY"
    assert reset.homed is True
    assert reset.position_at_slot_l == 1
    assert reset.station_l_position == 1
    assert reset.station_l_state == "EMPTY"
    assert reset.station_l_compartment_id is None

    with SqliteUnitOfWork(database) as uow:
        assert uow.compartments.list_all() == ()
        assert uow.placements.list_all() == ()
        assert uow.medications.list_all() == ()
        assert uow.schedules.list_all() == ()
        assert uow.scheduled_doses.list_all() == ()
        assert uow.events.list_alerts() == ()
        assert uow.events.list_system_events() == ()


def test_repeated_loads_follow_v4b_secure_storage_sequence(tmp_path: Path) -> None:
    service, database = _service(tmp_path)
    service.home()

    first = service.insert_compartment("C-1")
    second = service.insert_compartment("C-2")
    third = service.insert_compartment("C-3")

    assert first.position_at_slot_l == 2
    assert second.position_at_slot_l == 3
    assert third.position_at_slot_l == 4
    assert third.station_l_state == "EMPTY"
    assert third.station_l_compartment_id is None

    with SqliteUnitOfWork(database) as uow:
        placements = {
            placement.compartment_id: placement.carrier_position.index
            for placement in uow.placements.list_all()
        }

    assert placements == {"C-1": 1, "C-2": 2, "C-3": 3}


def test_stale_full_presence_does_not_hide_empty_carrier_position(tmp_path: Path) -> None:
    service, _database = _service(tmp_path)
    service.home()
    service.force_handoff_state("FULLY_PRESENT")

    inserted = service.insert_compartment("C-1")

    assert inserted.position_at_slot_l == 2
    assert inserted.station_l_compartment_id is None
    assert inserted.station_l_state == "EMPTY"


def test_v4_full_26_scenario_qa_harness_and_secure_capacity_guard(tmp_path: Path) -> None:
    service, database = _service(tmp_path)
    reset = service.reset_all()
    assert reset.position_at_slot_l == 1

    def insert(cid: str, expected_l: int) -> None:
        transient = service.qa_insert_only(cid)
        assert transient.station_l_compartment_id == cid
        stored = service.qa_store()
        assert stored.position_at_slot_l == expected_l
        assert stored.station_l_compartment_id is None
        assert stored.station_l_state == "EMPTY"

    def success(cid: str, expected_l: int) -> None:
        checked = service.qa_check_at_a(cid)
        assert checked.position_at_station_a == _position(cid)
        presented = service.qa_dispense_at_l(cid)
        assert presented.station_l_compartment_id == cid
        service.qa_consume_or_timeout(cid)
        stored = service.qa_store()
        assert stored.position_at_slot_l == expected_l
        assert stored.station_l_compartment_id is None

    def fail(cid: str, expected_l: int) -> None:
        service.qa_check_at_a(cid)
        service.qa_fail_check(cid)
        stored = service.qa_store()
        assert stored.position_at_slot_l == expected_l
        with SqliteUnitOfWork(database) as uow:
            compartment = uow.compartments.get(cid)
            assert compartment is not None
            assert compartment.lifecycle.value == "ERROR"

    def remove(cid: str, expected_l: int) -> None:
        service.qa_remove(cid)
        stored = service.qa_store()
        assert stored.position_at_slot_l == expected_l
        assert stored.station_l_compartment_id is None

    def _position(cid: str) -> int:
        with SqliteUnitOfWork(database) as uow:
            placement = uow.placements.get_for_compartment(cid)
            assert placement is not None
            return placement.carrier_position.index

    insert("C-1", 2)
    insert("C-2", 3)
    insert("C-3", 4)
    insert("C-4", 5)
    insert("C-5", 6)
    success("C-1", 6)
    success("C-2", 6)
    success("C-3", 6)
    insert("C-1", 7)
    insert("C-2", 8)
    fail("C-4", 8)
    success("C-5", 8)
    insert("C-6", 9)
    insert("C-7", 10)
    insert("C-8", 11)
    fail("C-1", 11)
    insert("C-9", 12)
    insert("C-5", 1)
    insert("C-11", 2)
    insert("C-3", 3)
    remove("C-4", 3)
    remove("C-1", 3)
    insert("C-4", 4)
    insert("C-1", 5)  # Corrected PrototypeDesignV4/spreadsheet typo.
    insert("C-10", 6)

    with SqliteUnitOfWork(database) as uow:
        placements = {
            item.carrier_position.index: item.compartment_id for item in uow.placements.list_all()
        }
    assert placements == {
        1: "C-11",
        2: "C-3",
        3: "C-4",
        4: "C-1",
        5: "C-10",
        7: "C-2",
        8: "C-6",
        9: "C-7",
        10: "C-8",
        11: "C-9",
        12: "C-5",
    }

    # Even though P6 is physically empty, it is the mandatory secure-storage reserve
    # at Slot L. A twelfth insertion must be rejected before it changes persistence.
    with pytest.raises(Exception, match="full|secure storage"):
        service.insert_compartment("C-12")

    with SqliteUnitOfWork(database) as uow:
        assert len(uow.placements.list_all()) == 11
        assert uow.placements.get_for_compartment("C-12") is None
