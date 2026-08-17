"""M3 guided Station-L loading workflow tests."""

from collections.abc import Callable
from pathlib import Path

from medicine_dispenser.adapters.device import SimulatedDeviceAdapter
from medicine_dispenser.adapters.vision import SimulatedVisionAdapter
from medicine_dispenser.application import LoadCompartmentWorkflow
from medicine_dispenser.domain.enums import CompartmentLifecycle, Station, StationLHandoffState
from medicine_dispenser.domain.models import Medication
from medicine_dispenser.persistence import Database, SqliteUnitOfWork
from medicine_dispenser.ports import VerificationDecision


def _build(
    tmp_path: Path,
) -> tuple[
    Callable[[], SqliteUnitOfWork],
    SimulatedDeviceAdapter,
    SimulatedVisionAdapter,
    LoadCompartmentWorkflow,
]:
    database = Database(tmp_path / "m3.db")
    database.initialize()

    def factory() -> SqliteUnitOfWork:
        return SqliteUnitOfWork(database)

    with factory() as uow:
        uow.medications.save(Medication(1, "Medication A", "10 mg"))
        uow.commit()

    device = SimulatedDeviceAdapter()
    device.home()
    vision = SimulatedVisionAdapter()

    def sync() -> None:
        device.force_handoff_state(None)
        with factory() as uow:
            pose = uow.carousel.get() or device.get_status().pose
            placements = tuple(uow.placements.list_all())
        device.synchronize(pose, placements)

    workflow = LoadCompartmentWorkflow(
        unit_of_work_factory=factory,
        device=device,
        vision=vision,
        on_persistence_changed=sync,
    )
    return factory, device, vision, workflow


def test_successful_load_commits_verified_content_and_repositions(tmp_path: Path) -> None:
    factory, device, _vision, workflow = _build(tmp_path)

    started = workflow.begin(compartment_id="C-1", contents=[(1, 2)])
    assert started.target_position_code == "P12"

    device.force_handoff_state(StationLHandoffState.FULLY_PRESENT)
    detected = workflow.observe_insertion()
    assert detected.phase.value == "INSERTION_DETECTED"

    completed = workflow.verify_and_complete()
    assert completed.phase.value == "COMPLETED"
    assert completed.completed_position == 12
    assert completed.next_access_position is not None

    with factory() as uow:
        compartment = uow.compartments.get("C-1")
        placement = uow.placements.get_for_compartment("C-1")
        contents = uow.compartment_medications.list_for_compartment("C-1")
        inspections = uow.events.list_inspections()
        system_events = uow.events.list_system_events()

    assert compartment is not None
    assert compartment.lifecycle is CompartmentLifecycle.VERIFIED
    assert placement is not None and placement.carrier_position.index == 12
    assert [(item.medication_id, item.quantity) for item in contents] == [(1, 2)]
    assert inspections[-1].station is Station.L
    assert system_events[-1].event_type == "COMPARTMENT_LOAD_VERIFIED"
    assert device.get_handoff_state() is StationLHandoffState.EMPTY


def test_verification_failure_does_not_persist_placement(tmp_path: Path) -> None:
    factory, device, vision, workflow = _build(tmp_path)
    vision.configure(medication=VerificationDecision.MISMATCH)

    workflow.begin(compartment_id="C-7", contents=[(1, 1)])
    device.force_handoff_state(StationLHandoffState.FULLY_PRESENT)
    workflow.observe_insertion()
    result = workflow.verify_and_complete()

    assert result.phase.value == "VERIFICATION_FAILED"
    assert result.medication_verification == "MISMATCH"

    with factory() as uow:
        assert uow.placements.get_for_compartment("C-7") is None
        assert uow.compartments.get("C-7") is None
        assert uow.compartment_medications.list_for_compartment("C-7") == ()
