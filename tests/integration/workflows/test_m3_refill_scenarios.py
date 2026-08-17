"""Acceptance-style M3 loading and arbitrary-order refill scenarios."""

from pathlib import Path

from medicine_dispenser.adapters.device import SimulatedDeviceAdapter
from medicine_dispenser.adapters.vision import SimulatedVisionAdapter
from medicine_dispenser.application import LoadCompartmentWorkflow, SimulatorDevelopmentService
from medicine_dispenser.domain.enums import Station
from medicine_dispenser.domain.models import Medication
from medicine_dispenser.persistence import Database, SqliteUnitOfWork


def test_initial_c1_to_c11_loading_and_out_of_order_refill(tmp_path: Path) -> None:
    database = Database(tmp_path / "scenario.db")
    database.initialize()

    def factory() -> SqliteUnitOfWork:
        return SqliteUnitOfWork(database)

    with factory() as uow:
        uow.medications.save(Medication(1, "Medication A"))
        uow.commit()

    device = SimulatedDeviceAdapter()
    development = SimulatorDevelopmentService(
        unit_of_work_factory=factory,
        device=device,
        controls=device,
    )
    development.initialize_from_persistence()
    development.home()

    def sync() -> None:
        development.force_handoff_state("AUTO")
        development.initialize_from_persistence()

    loader = LoadCompartmentWorkflow(
        unit_of_work_factory=factory,
        device=device,
        vision=SimulatedVisionAdapter(),
        on_persistence_changed=sync,
    )

    def load(c_id: str) -> None:
        loader.begin(compartment_id=c_id, contents=[(1, 1)])
        development.force_handoff_state("FULLY_PRESENT")
        loader.observe_insertion()
        result = loader.verify_and_complete()
        assert result.phase.value == "COMPLETED"
        loader.clear()

    for index in range(1, 12):
        load(f"C-{index}")

    with factory() as uow:
        initial = {
            item.compartment_id: item.carrier_position.index for item in uow.placements.list_all()
        }
    assert len(initial) == 11
    assert len(set(initial.values())) == 11
    unaffected = {
        c_id: position for c_id, position in initial.items() if c_id not in {"C-1", "C-2", "C-4"}
    }

    # Remove C-1, C-2 and C-4 while leaving C-3 and every other installed mapping intact.
    for c_id in ("C-1", "C-2", "C-4"):
        with factory() as uow:
            placement = uow.placements.get_for_compartment(c_id)
            assert placement is not None
        development.move(position=placement.carrier_position.index, station=Station.L.value)
        development.remove_compartment()

    # Refill in the requested arbitrary C-ID subset order. The workflow never assumes
    # that C-ID numeric order equals rotating carrier position order.
    for c_id in ("C-1", "C-2", "C-4"):
        load(c_id)

    with factory() as uow:
        final = {
            item.compartment_id: item.carrier_position.index for item in uow.placements.list_all()
        }

    assert len(final) == 11
    assert all(final[c_id] == position for c_id, position in unaffected.items())
    assert {"C-1", "C-2", "C-4"}.issubset(final)
