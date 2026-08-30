"""PrototypeDesignV4 grouped dispensing acceptance tests."""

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
    DispenseGroupingMode,
    ScheduledDoseState,
    StorageAcceptanceOutcome,
)
from medicine_dispenser.domain.models import (
    CarouselPose,
    CarrierPosition,
    CompartmentMedication,
    CompartmentPlacement,
    DispenseGroupingDecision,
    DoseAssignment,
    Medication,
    Patient,
    RemovableCompartment,
    Schedule,
    ScheduledDose,
)
from medicine_dispenser.persistence import Database, SqliteUnitOfWork


def test_same_time_medications_share_one_physical_compartment(tmp_path: Path) -> None:
    database = Database(tmp_path / "v4_group.db")
    database.initialize()

    def factory() -> SqliteUnitOfWork:
        return SqliteUnitOfWork(database)

    with factory() as uow:
        uow.patients.save(Patient(1, "Patient", "Asia/Jakarta"))
        uow.medications.save(Medication(1, "Medication A", "10 mg"))
        uow.medications.save(Medication(2, "Medication B", "20 mg"))
        for schedule_id, medication_id, quantity in ((1, 1, 1), (2, 2, 2)):
            uow.schedules.save(
                Schedule(
                    schedule_id=schedule_id,
                    patient_id=1,
                    medication_id=medication_id,
                    quantity=quantity,
                    time_of_day=time(8, 0),
                    recurrence_rule="DAILY",
                    start_date=date(2026, 8, 18),
                    timezone="Asia/Jakarta",
                )
            )
        uow.compartments.save(
            RemovableCompartment(
                "C-1",
                lifecycle=CompartmentLifecycle.VERIFIED,
                content_validity=ContainerContentValidity.MATCHED,
                storage_outcome=StorageAcceptanceOutcome.ACCEPTED_ASSIGNED,
            )
        )
        uow.placements.save(CompartmentPlacement("C-1", CarrierPosition(1)))
        uow.compartment_medications.save(CompartmentMedication("C-1", 1, 1))
        uow.compartment_medications.save(CompartmentMedication("C-1", 2, 2))
        due_at = datetime(2026, 8, 18, 1, 0, tzinfo=UTC)
        uow.scheduled_doses.save(ScheduledDose(1, 1, due_at))
        uow.scheduled_doses.save(ScheduledDose(2, 2, due_at))
        uow.dose_assignments.save(DoseAssignment(1, 1, "C-1"))
        uow.dose_assignments.save(DoseAssignment(2, 2, "C-1"))
        uow.grouping_decisions.save(
            DispenseGroupingDecision(
                1,
                1,
                (1, 2),
                "morning",
                DispenseGroupingMode.TOGETHER,
                date(2026, 8, 18),
            )
        )
        uow.carousel.save(CarouselPose.home())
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
    workflow = ScheduledDoseWorkflow(
        unit_of_work_factory=factory,
        device=device,
        vision=vision,
        clock=clock,
        pre_gate_human_confirmation_required=False,
        on_persistence_changed=sync,
    )
    orchestrator = DoseOrchestrator(
        unit_of_work_factory=factory,
        clock=clock,
        scheduling=SchedulingService(factory, clock),
        scheduled_dose_workflow=workflow,
        pickup_workflow=PickupWorkflow(
            unit_of_work_factory=factory,
            device=device,
            clock=clock,
            on_persistence_changed=sync,
        ),
    )

    clock.advance(timedelta(minutes=1))
    result = orchestrator.tick()
    assert result.created_dose_ids == ()

    with factory() as uow:
        doses = tuple(uow.scheduled_doses.list_all())
        assignments = tuple(uow.dose_assignments.list_all())
        placement = uow.placements.get_for_compartment("C-1")
        compartment = uow.compartments.get("C-1")
        inspections = tuple(uow.events.list_inspections())

    assert {dose.state for dose in doses} == {ScheduledDoseState.DISPENSED}
    assert {assignment.container_id for assignment in assignments} == {"C-1"}
    assert placement is None
    assert compartment is not None
    assert compartment.lifecycle is CompartmentLifecycle.REMOVED
    assert len(inspections) == 2

    overview = orchestrator.overview()
    assert len(overview.events) == 1
    event = overview.events[0]
    assert event.scheduled_dose_ids == (1, 2)
    assert event.container_id == "C-1"
    assert event.state == ScheduledDoseState.DISPENSED.value
