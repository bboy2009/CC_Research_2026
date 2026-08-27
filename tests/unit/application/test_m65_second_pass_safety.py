from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from medicine_dispenser.adapters.clock import SimulatedClock
from medicine_dispenser.adapters.device import SimulatedDeviceAdapter
from medicine_dispenser.adapters.vision import SimulatedVisionAdapter
from medicine_dispenser.application.assignment_release import AssignmentReleaseService
from medicine_dispenser.application.container_storage_acceptance import (
    ContainerStorageAcceptanceWorkflow,
)
from medicine_dispenser.application.vision_gate_approval import VisionGateApprovalService
from medicine_dispenser.domain.enums import (
    ContainerContentValidity,
    ContainerLifecycle,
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
    DoseAssignment,
    Medication,
    Patient,
    Schedule,
    ScheduledDose,
)
from medicine_dispenser.persistence import Database, SqliteUnitOfWork
from medicine_dispenser.ports.vision_port import VerificationDecision


def _factory(database: Database) -> Callable[[], SqliteUnitOfWork]:
    return lambda: SqliteUnitOfWork(database)


def test_blocked_dose_keeps_assignment_but_failed_dose_releases_with_audit(
    tmp_path: Path,
) -> None:
    database = Database(tmp_path / "release.db")
    database.initialize()
    factory = _factory(database)
    due = datetime(2026, 8, 26, 1, 0, tzinfo=UTC)
    with factory() as uow:
        uow.patients.save(Patient(1, "Patient", "UTC"))
        uow.medications.save(Medication(1, "Medicine"))
        uow.schedules.save(
            Schedule(1, 1, 1, 1, due.timetz().replace(tzinfo=None), "DAILY", due.date(), "UTC")
        )
        uow.containers.save(Container("C-1"))
        uow.containers.save(Container("C-2"))
        uow.scheduled_doses.save(ScheduledDose(1, 1, due, ScheduledDoseState.BLOCKED))
        uow.scheduled_doses.save(ScheduledDose(2, 1, due, ScheduledDoseState.FAILED))
        uow.dose_assignments.save(DoseAssignment(1, 1, "C-1"))
        uow.dose_assignments.save(DoseAssignment(2, 2, "C-2"))
        uow.commit()

    released = AssignmentReleaseService(
        factory, SimulatedClock(datetime(2026, 8, 26, 3, 0, tzinfo=UTC))
    ).release_terminal_assignments()

    assert released == (2,)
    with factory() as uow:
        assert uow.dose_assignments.get_for_dose(1) is not None
        assert uow.dose_assignments.get_for_dose(2) is None
        events = uow.events.list_system_events()
    assert any(event.event_type == "DOSE_ASSIGNMENT_RELEASED" for event in events)


def test_unverifiable_forced_storage_preserves_declared_contents(tmp_path: Path) -> None:
    database = Database(tmp_path / "storage.db")
    database.initialize()
    factory = _factory(database)
    with factory() as uow:
        uow.medications.save(Medication(7, "Medicine 7"))
        uow.containers.save(
            Container(
                "C-4",
                lifecycle=ContainerLifecycle.LOADED,
                content_validity=ContainerContentValidity.MATCHED,
                storage_outcome=StorageAcceptanceOutcome.ACCEPTED_ASSIGNED,
            )
        )
        uow.container_medications.save(ContainerMedication("C-4", 7, 2))
        uow.carousel.save(CarouselPose(CarrierSlot(1)))
        uow.commit()

    device = SimulatedDeviceAdapter()
    device.home()
    vision = SimulatedVisionAdapter()
    vision.configure(medication=VerificationDecision.AMBIGUOUS)
    workflow = ContainerStorageAcceptanceWorkflow(
        unit_of_work_factory=factory,
        device=device,
        vision=vision,
        clock=SimulatedClock(datetime(2026, 8, 26, 1, 0, tzinfo=UTC)),
    )

    result = workflow.accept(
        container_id="C-4",
        mode=StorageMatchMode.AUTOMATIC,
        force_storage=True,
    )

    assert result.outcome is StorageAcceptanceOutcome.ACCEPTED_UNASSIGNED
    with factory() as uow:
        contents = uow.container_medications.list_for_container("C-4")
        container = uow.containers.get("C-4")
    assert [(item.medication_id, item.quantity) for item in contents] == [(7, 2)]
    assert container is not None
    assert container.content_validity is ContainerContentValidity.UNKNOWN


def test_vision_gate_approval_is_persisted_and_auditable(tmp_path: Path) -> None:
    database = Database(tmp_path / "vision-gate.db")
    database.initialize()
    service = VisionGateApprovalService(_factory(database))
    assert service.status().approved is False

    status = service.approve(
        actor=ActorContext("quality-1", "SERVICE"),
        approved_at=datetime(2026, 8, 26, 2, 0, tzinfo=UTC),
        validation_reference="vision-validation-run-2026-08-26",
    )

    assert status.approved is True
    assert status.validation_reference == "vision-validation-run-2026-08-26"
    assert status.actor is not None and status.actor.actor_id == "quality-1"
