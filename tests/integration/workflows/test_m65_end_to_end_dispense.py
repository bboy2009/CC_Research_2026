from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path

from medicine_dispenser.adapters.clock import SimulatedClock
from medicine_dispenser.adapters.device import SimulatedDeviceAdapter
from medicine_dispenser.adapters.vision import SimulatedVisionAdapter
from medicine_dispenser.application.container_storage_acceptance import (
    ContainerStorageAcceptanceWorkflow,
)
from medicine_dispenser.application.dispense_event_materializer import (
    OccurrenceWithSchedule,
    materialize_device_dispense_events,
)
from medicine_dispenser.application.pre_gate_confirmation import PreGateConfirmationService
from medicine_dispenser.application.scheduled_dose_workflow import ScheduledDoseWorkflow
from medicine_dispenser.domain.enums import (
    ContainerContentValidity,
    ContainerLifecycle,
    InspectionAuthorizationSource,
    PositionLHandoffState,
    PreGateConfirmationState,
    ScheduledDoseState,
    StorageAcceptanceOutcome,
    StorageMatchMode,
)
from medicine_dispenser.domain.models import (
    ActorContext,
    CarouselPose,
    CarrierSlot,
    Container,
    ContainerMedication,
    ContainerPlacement,
    DoseAssignment,
    Medication,
    Patient,
    Schedule,
    ScheduledDose,
)
from medicine_dispenser.persistence import Database, SqliteUnitOfWork

type Scenario = tuple[
    Database,
    SimulatedClock,
    SimulatedDeviceAdapter,
    PreGateConfirmationService,
    ScheduledDoseWorkflow,
]


def _scenario(tmp_path: Path) -> Scenario:
    database = Database(tmp_path / "m65-e2e.db")
    database.initialize()

    def uow() -> SqliteUnitOfWork:
        return SqliteUnitOfWork(database)

    due_at = datetime(2026, 8, 26, 1, 0, tzinfo=UTC)
    with uow() as work:
        work.patients.save(Patient(1, "Patient", "Asia/Jakarta"))
        work.medications.save(Medication(1, "Medicine A", "10 mg"))
        work.schedules.save(
            Schedule(
                1,
                1,
                1,
                1,
                time(8, 0),
                "DAILY",
                date(2026, 8, 26),
                "Asia/Jakarta",
            )
        )
        work.scheduled_doses.save(ScheduledDose(1, 1, due_at))
        work.containers.save(
            Container(
                "C-9",
                lifecycle=ContainerLifecycle.LOADED,
                content_validity=ContainerContentValidity.MATCHED,
                storage_outcome=StorageAcceptanceOutcome.ACCEPTED_ASSIGNED,
            )
        )
        work.container_medications.save(ContainerMedication("C-9", 1, 1))
        work.placements.save(ContainerPlacement("C-9", CarrierSlot(4)))
        work.dose_assignments.save(DoseAssignment(1, 1, "C-9"))
        work.carousel.save(CarouselPose(CarrierSlot(4)))
        work.commit()

    device = SimulatedDeviceAdapter()
    with uow() as work:
        device.synchronize(
            work.carousel.get() or CarouselPose(CarrierSlot(4)),
            work.placements.list_all(),
        )
    device.home()
    clock = SimulatedClock(due_at)
    vision = SimulatedVisionAdapter()
    confirmation = PreGateConfirmationService(
        unit_of_work_factory=uow,
        clock=clock,
        timeout_minutes=15,
    )
    workflow = ScheduledDoseWorkflow(
        unit_of_work_factory=uow,
        device=device,
        vision=vision,
        clock=clock,
        pre_gate_confirmation=confirmation,
        pre_gate_human_confirmation_required=True,
        inspection_authorization_source=InspectionAuthorizationSource.HUMAN_CONFIRMED,
    )
    return database, clock, device, confirmation, workflow


def test_human_confirmation_allows_end_to_end_dispense(tmp_path: Path) -> None:
    database, _clock, _device, confirmation, workflow = _scenario(tmp_path)

    assert workflow.process_due() == (1,)
    pending = confirmation.pending()
    assert len(pending) == 1
    assert pending[0].state is PreGateConfirmationState.PENDING

    confirmation.decide(
        pending[0].confirmation_id,
        approved=True,
        actor=ActorContext("caregiver-1", "CAREGIVER"),
    )
    assert workflow.process_due() == (1,)

    with SqliteUnitOfWork(database) as work:
        dose = work.scheduled_doses.get(1)
        inspections = work.events.list_inspections()
        presentations = work.events.list_presentations()
    assert dose is not None and dose.state is ScheduledDoseState.DISPENSED
    assert inspections[-1].authorization_source is InspectionAuthorizationSource.HUMAN_CONFIRMED
    assert presentations[-1].container_id == "C-9"


def test_confirmation_timeout_aborts_and_blocks(tmp_path: Path) -> None:
    database, clock, device, confirmation, workflow = _scenario(tmp_path)
    workflow.process_due()
    pending = confirmation.pending()[0]
    clock.advance(timedelta(minutes=16))
    confirmation.expire_if_due(pending.event_key)
    workflow.process_due()

    with SqliteUnitOfWork(database) as work:
        dose = work.scheduled_doses.get(1)
        occupied_slots = {placement.carrier_slot.index for placement in work.placements.list_all()}
    assert dose is not None and dose.state is ScheduledDoseState.BLOCKED
    assert device.get_status().pose.is_stable_storage_pose(occupied_slots)


def test_storage_acceptance_assignment_flows_into_dispense(tmp_path: Path) -> None:
    database = Database(tmp_path / "accept-to-dispense.db")
    database.initialize()

    def uow() -> SqliteUnitOfWork:
        return SqliteUnitOfWork(database)

    due_at = datetime(2026, 8, 26, 2, 0, tzinfo=UTC)
    with uow() as work:
        work.patients.save(Patient(1, "Patient", "Asia/Jakarta"))
        work.medications.save(Medication(1, "Medicine A", "10 mg"))
        schedule = Schedule(
            1,
            1,
            1,
            1,
            time(9, 0),
            "DAILY",
            date(2026, 8, 26),
            "Asia/Jakarta",
        )
        work.schedules.save(schedule)
        work.scheduled_doses.save(ScheduledDose(1, 1, due_at))
        work.carousel.save(CarouselPose.home())
        work.commit()

    device = SimulatedDeviceAdapter()
    device.home()
    clock = SimulatedClock(due_at - timedelta(hours=1))
    vision = SimulatedVisionAdapter()

    def sync_device() -> None:
        with uow() as work:
            pose = work.carousel.get() or CarouselPose.home()
            placements = work.placements.list_all()
        device.synchronize(pose, placements)

    acceptance = ContainerStorageAcceptanceWorkflow(
        unit_of_work_factory=uow,
        device=device,
        vision=vision,
        clock=clock,
        on_persistence_changed=sync_device,
    )
    event_key = materialize_device_dispense_events(
        (OccurrenceWithSchedule(ScheduledDose(1, 1, due_at), schedule),),
        (),
    )[0].event_key
    accepted = acceptance.accept(
        container_id="C-11",
        mode=StorageMatchMode.MANUAL,
        manual_event_key=event_key,
        force_storage=False,
    )
    assert accepted.outcome is StorageAcceptanceOutcome.ACCEPTED_ASSIGNED

    with uow() as work:
        assignment = work.dose_assignments.get_for_dose(1)
        container = work.containers.get("C-11")
    assert assignment is not None and assignment.container_id == "C-11"
    assert container is not None
    assert container.content_validity is ContainerContentValidity.MATCHED

    confirmation = PreGateConfirmationService(
        unit_of_work_factory=uow,
        clock=clock,
        timeout_minutes=15,
    )
    workflow = ScheduledDoseWorkflow(
        unit_of_work_factory=uow,
        device=device,
        vision=vision,
        clock=clock,
        pre_gate_confirmation=confirmation,
        pre_gate_human_confirmation_required=True,
        inspection_authorization_source=InspectionAuthorizationSource.HUMAN_CONFIRMED,
    )
    device.home()
    device.force_handoff_state(PositionLHandoffState.EMPTY)
    clock.set(due_at)
    assert workflow.process_due() == (1,)
    pending = confirmation.pending()
    assert len(pending) == 1
    confirmation.decide(
        pending[0].confirmation_id,
        approved=True,
        actor=ActorContext("caregiver-2", "CAREGIVER"),
    )
    device.force_handoff_state(PositionLHandoffState.EMPTY)
    assert workflow.process_due() == (1,)

    with uow() as work:
        dose = work.scheduled_doses.get(1)
    assert dose is not None and dose.state is ScheduledDoseState.DISPENSED
