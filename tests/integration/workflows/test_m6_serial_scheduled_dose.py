"""M6 acceptance: M4 V4b dose workflow through SerialDeviceAdapter."""

from collections.abc import Sequence
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path

from medicine_dispenser.adapters.clock import SimulatedClock
from medicine_dispenser.adapters.device import (
    FirmwareProtocolSimulator,
    FirmwareSimulatorControls,
    FirmwareSimulatorTransport,
    SerialDeviceAdapter,
)
from medicine_dispenser.application import (
    DoseOrchestrator,
    PickupWorkflow,
    ScheduledDoseWorkflow,
    SchedulingService,
    SimulatorDevelopmentService,
)
from medicine_dispenser.domain.enums import (
    BasePosition,
    CompartmentLifecycle,
    ContainerContentValidity,
    ScheduledDoseState,
    StorageAcceptanceOutcome,
)
from medicine_dispenser.domain.models import (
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
from medicine_dispenser.ports.vision_port import VerificationDecision, VerificationResult


class _MatchingVision:
    def verify_container_identity(
        self,
        *,
        expected_c_id: str,
        base_position: BasePosition,
        image_reference: str | None = None,
    ) -> VerificationResult:
        del expected_c_id, base_position, image_reference
        return VerificationResult(VerificationDecision.MATCH)

    def verify_medication(
        self,
        *,
        expected_contents: Sequence[CompartmentMedication],
        base_position: BasePosition,
        image_reference: str | None = None,
    ) -> VerificationResult:
        del expected_contents, base_position, image_reference
        return VerificationResult(VerificationDecision.MATCH)


def test_m4_v4b_dose_runs_unchanged_through_serial_firmware_simulator(
    tmp_path: Path,
) -> None:
    database = Database(tmp_path / "m6_serial_workflow.db")
    database.initialize()

    def factory() -> SqliteUnitOfWork:
        return SqliteUnitOfWork(database)

    with factory() as uow:
        uow.patients.save(Patient(1, "Patient", "Asia/Jakarta"))
        uow.medications.save(Medication(1, "Medicine A", "10 mg"))
        uow.schedules.save(
            Schedule(
                schedule_id=1,
                patient_id=1,
                medication_id=1,
                quantity=1,
                time_of_day=time(8, 0),
                recurrence_rule="DAILY",
                start_date=date(2026, 8, 24),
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
        uow.scheduled_doses.save(ScheduledDose(1, 1, datetime(2026, 8, 24, 1, 0, tzinfo=UTC)))
        uow.dose_assignments.save(DoseAssignment(1, 1, "C-1"))
        uow.carousel.save(CarouselPose.home())
        uow.commit()

    firmware = FirmwareProtocolSimulator()
    transport = FirmwareSimulatorTransport(firmware)
    device = SerialDeviceAdapter(transport=transport, response_timeout_seconds=0.1)
    controls = FirmwareSimulatorControls(firmware)
    development = SimulatorDevelopmentService(
        unit_of_work_factory=factory,
        device=device,
        controls=controls,
    )
    development.initialize_from_persistence()
    development.home()

    def sync() -> None:
        development.initialize_from_persistence()

    clock = SimulatedClock(datetime(2026, 8, 24, 0, 59, tzinfo=UTC))
    workflow = ScheduledDoseWorkflow(
        unit_of_work_factory=factory,
        device=device,
        vision=_MatchingVision(),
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
        dose = uow.scheduled_doses.get(1)
        placement = uow.placements.get_for_compartment("C-1")
        compartment = uow.compartments.get("C-1")

    assert dose is not None and dose.state is ScheduledDoseState.DISPENSED
    assert placement is None
    assert compartment is not None
    assert compartment.lifecycle is CompartmentLifecycle.REMOVED
    assert device.status_established is True
