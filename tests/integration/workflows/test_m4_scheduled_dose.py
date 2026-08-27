"""Acceptance-style M4 complete simulated scheduled-dose workflow tests."""

from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path

from medicine_dispenser.adapters.clock import SimulatedClock
from medicine_dispenser.adapters.device import SimulatedDeviceAdapter
from medicine_dispenser.adapters.vision import SimulatedVisionAdapter
from medicine_dispenser.application import (
    DoseOrchestrator,
    PickupWorkflow,
    ScheduledDoseWorkflow,
    SchedulingService,
    SimulatorDevelopmentService,
)
from medicine_dispenser.domain.enums import (
    CompartmentLifecycle,
    ContainerContentValidity,
    ScheduledDoseState,
    StationLHandoffState,
    StorageAcceptanceOutcome,
)
from medicine_dispenser.domain.models import (
    ActorContext,
    CarouselPose,
    CarrierPosition,
    CompartmentMedication,
    CompartmentPlacement,
    DoseAssignment,
    Medication,
    Patient,
    RemovableCompartment,
    Schedule,
    ScheduledDose,
)
from medicine_dispenser.persistence import Database, SqliteUnitOfWork
from medicine_dispenser.ports.vision_port import VerificationDecision


def _build_scenario(
    tmp_path: Path,
    *,
    compartments: tuple[str, ...] = ("C-1",),
    schedules: int = 1,
) -> tuple[
    Database,
    SimulatedClock,
    SimulatedDeviceAdapter,
    SimulatedVisionAdapter,
    DoseOrchestrator,
]:
    database = Database(tmp_path / "m4.db")
    database.initialize()

    def factory() -> SqliteUnitOfWork:
        return SqliteUnitOfWork(database)

    with factory() as uow:
        uow.patients.save(Patient(1, "Patient", "Asia/Jakarta"))
        uow.medications.save(Medication(1, "Medicine A", "10 mg"))
        for schedule_id in range(1, schedules + 1):
            uow.schedules.save(
                Schedule(
                    schedule_id=schedule_id,
                    patient_id=1,
                    medication_id=1,
                    quantity=1,
                    time_of_day=time(8, schedule_id - 1),
                    recurrence_rule="DAILY",
                    start_date=date(2026, 8, 18),
                    timezone="Asia/Jakarta",
                )
            )
        for index, c_id in enumerate(compartments, start=1):
            uow.compartments.save(
                RemovableCompartment(
                    c_id,
                    lifecycle=CompartmentLifecycle.VERIFIED,
                    content_validity=ContainerContentValidity.MATCHED,
                    storage_outcome=StorageAcceptanceOutcome.ACCEPTED_ASSIGNED,
                )
            )
            uow.placements.save(CompartmentPlacement(c_id, CarrierPosition(index)))
            uow.compartment_medications.save(CompartmentMedication(c_id, 1, 1))
        for schedule_id in range(1, schedules + 1):
            due_at = datetime(2026, 8, 18, 1, schedule_id - 1, tzinfo=UTC)
            uow.scheduled_doses.save(ScheduledDose(schedule_id, schedule_id, due_at))
            uow.dose_assignments.save(
                DoseAssignment(schedule_id, schedule_id, compartments[schedule_id - 1])
            )
        uow.carousel.save(CarouselPose(CarrierPosition(1)))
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
        development.initialize_from_persistence()

    clock = SimulatedClock(datetime(2026, 8, 18, 0, 59, tzinfo=UTC))
    vision = SimulatedVisionAdapter()
    scheduler = SchedulingService(factory, clock)
    dose_workflow = ScheduledDoseWorkflow(
        unit_of_work_factory=factory,
        device=device,
        vision=vision,
        clock=clock,
        pre_gate_human_confirmation_required=False,
        on_persistence_changed=sync,
    )
    pickup = PickupWorkflow(
        unit_of_work_factory=factory,
        device=device,
        clock=clock,
        on_persistence_changed=sync,
    )
    orchestrator = DoseOrchestrator(
        unit_of_work_factory=factory,
        clock=clock,
        scheduling=scheduler,
        scheduled_dose_workflow=dose_workflow,
        pickup_workflow=pickup,
    )
    return database, clock, device, vision, orchestrator


def test_due_to_station_a_to_l_to_collected(tmp_path: Path) -> None:
    database, clock, device, _, orchestrator = _build_scenario(tmp_path)

    clock.advance(timedelta(minutes=1))
    result = orchestrator.tick()
    assert result.created_dose_ids == ()

    with SqliteUnitOfWork(database) as uow:
        dose = uow.scheduled_doses.get(1)
        assignment = uow.dose_assignments.get_for_dose(1)
        inspections = tuple(uow.events.list_inspections())
        presentations = tuple(uow.events.list_presentations())

    assert dose is not None and dose.state is ScheduledDoseState.DISPENSED
    assert assignment is not None and assignment.container_id == "C-1"
    assert inspections[-1].station.value == "A"
    assert presentations[-1].container_id == "C-1"
    assert device.get_status().pose.slot_at_position_a.index == 2

    device.force_handoff_state(StationLHandoffState.EMPTY)
    collected_id = orchestrator.mark_collected(
        1, ActorContext(actor_id="caregiver-test", role="CAREGIVER")
    )
    assert collected_id == 1

    with SqliteUnitOfWork(database) as uow:
        dose = uow.scheduled_doses.get(1)
        compartment = uow.compartments.get("C-1")
        placement = uow.placements.get_for_compartment("C-1")
        pickups = tuple(uow.events.list_pickups())

    assert dose is not None and dose.state is ScheduledDoseState.COLLECTED
    assert compartment is not None and compartment.lifecycle is CompartmentLifecycle.REMOVED
    assert placement is None
    assert pickups[-1].outcome.value == "COLLECTED"


def test_occupied_station_l_preserves_later_due_dose(tmp_path: Path) -> None:
    database, clock, device, _, orchestrator = _build_scenario(
        tmp_path,
        compartments=("C-1", "C-2"),
        schedules=2,
    )

    clock.advance(timedelta(minutes=1))
    orchestrator.tick()
    clock.advance(timedelta(minutes=1))
    orchestrator.tick()

    with SqliteUnitOfWork(database) as uow:
        doses = tuple(uow.scheduled_doses.list_all())

    assert doses[0].state is ScheduledDoseState.DISPENSED
    assert doses[1].state is ScheduledDoseState.WAITING_FOR_ACCESS

    device.force_handoff_state(StationLHandoffState.EMPTY)
    orchestrator.mark_collected(
        doses[0].scheduled_dose_id,
        ActorContext(actor_id="caregiver-test", role="CAREGIVER"),
    )
    orchestrator.tick()

    with SqliteUnitOfWork(database) as uow:
        first = uow.scheduled_doses.get(doses[0].scheduled_dose_id)
        second = uow.scheduled_doses.get(doses[1].scheduled_dose_id)

    assert first is not None and first.state is ScheduledDoseState.COLLECTED
    assert second is not None and second.state is ScheduledDoseState.DISPENSED


def test_failed_inspection_blocks_only_affected_dose(tmp_path: Path) -> None:
    database, clock, _, vision, orchestrator = _build_scenario(
        tmp_path,
        compartments=("C-1", "C-2"),
        schedules=2,
    )
    vision.configure(medication=VerificationDecision.MISMATCH)

    clock.advance(timedelta(minutes=1))
    orchestrator.tick()

    with SqliteUnitOfWork(database) as uow:
        doses = tuple(uow.scheduled_doses.list_all())
        c1 = uow.compartments.get("C-1")

    assert doses[0].state is ScheduledDoseState.BLOCKED
    assert c1 is not None and c1.lifecycle is CompartmentLifecycle.ERROR

    vision.configure(medication=VerificationDecision.MATCH)
    clock.advance(timedelta(minutes=1))
    orchestrator.tick()

    with SqliteUnitOfWork(database) as uow:
        doses = tuple(uow.scheduled_doses.list_all())

    assert doses[1].state is ScheduledDoseState.DISPENSED


def test_not_collected_keeps_later_due_waiting(tmp_path: Path) -> None:
    database, clock, _, _, orchestrator = _build_scenario(
        tmp_path,
        compartments=("C-1", "C-2"),
        schedules=2,
    )

    clock.advance(timedelta(minutes=1))
    orchestrator.tick()
    clock.advance(timedelta(minutes=6))
    orchestrator.tick()

    with SqliteUnitOfWork(database) as uow:
        doses = tuple(uow.scheduled_doses.list_all())

    # Without validated pickup sensing, collection is caregiver-asserted.
    # Six minutes is below both the 30-minute reminder and 120-minute ambiguity timeout.
    assert doses[0].state is ScheduledDoseState.DISPENSED
    assert doses[1].state is ScheduledDoseState.WAITING_FOR_ACCESS
