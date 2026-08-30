"""Composition root and executable entry point for the Medicine Dispenser backend."""

import argparse
import logging
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path

import uvicorn
from fastapi import FastAPI

from medicine_dispenser.adapters.camera import FileCameraAdapter, OpenCVCameraAdapter
from medicine_dispenser.adapters.clock import SimulatedClock, SystemClock
from medicine_dispenser.adapters.device import (
    FirmwareProtocolSimulator,
    FirmwareSimulatorControls,
    FirmwareSimulatorTransport,
    PySerialTransport,
    SerialDeviceAdapter,
    SimulatedDeviceAdapter,
)
from medicine_dispenser.adapters.notification import LoggingNotificationAdapter
from medicine_dispenser.adapters.vision import (
    CalibrationCatalog,
    CascadingVisionProvider,
    HybridVisionAdapter,
    ProductionVisionAdapter,
    SimulatedVisionAdapter,
    VisionEvidenceStore,
)
from medicine_dispenser.api import create_app
from medicine_dispenser.application import (
    AssignmentReleaseService,
    ContainerStorageAcceptanceWorkflow,
    DoseOrchestrator,
    LoadContainerWorkflow,
    MedicationPlanWorkflow,
    MedicineDispenserService,
    PickupWorkflow,
    PositionLClearanceWorkflow,
    PreGateConfirmationService,
    PreparationPlanningService,
    PreparationProjectionService,
    RefillWorkflow,
    ScheduledDoseWorkflow,
    SchedulingService,
    SimulatedDoseClockService,
    SimulatorDevelopmentService,
    VisionStatusService,
    VisionStatusView,
)
from medicine_dispenser.application.container_recovery import ContainerRecoveryWorkflow
from medicine_dispenser.application.vision_gate_approval import VisionGateApprovalService
from medicine_dispenser.config.logging_config import configure_logging
from medicine_dispenser.config.settings import Settings
from medicine_dispenser.domain.enums import BasePosition, InspectionAuthorizationSource
from medicine_dispenser.domain.models import Patient
from medicine_dispenser.persistence import Database, SqliteUnitOfWork
from medicine_dispenser.ports import CameraPort, DevicePort, SimulationControlPort, VisionPort

logger = logging.getLogger(__name__)


def create_settings() -> Settings:
    """Create validated runtime settings."""

    return Settings()


def _compose_vision(runtime_settings: Settings) -> tuple[VisionPort, VisionStatusService]:
    """Compose simulated or M5 production medication vision."""

    simulated = SimulatedVisionAdapter()
    if runtime_settings.vision_mode == "simulated":
        return simulated, VisionStatusService(
            VisionStatusView(
                mode="simulated",
                provider="simulated",
                primary_model=None,
                fallback_model=None,
                fallback_confidence_threshold=None,
                calibrated_medications=0,
                minimum_confidence=None,
                gating_enabled=False,
                identity_mode="simulated",
                note="Deterministic M3/M4 vision adapter.",
            )
        )

    calibration = CalibrationCatalog.load(runtime_settings.vision_calibration_directory)
    evidence_store = VisionEvidenceStore(
        runtime_settings.vision_evidence_directory,
        generate_annotation=runtime_settings.vision_generate_annotations,
    )
    camera: CameraPort
    if runtime_settings.vision_camera_mode == "opencv":
        camera = OpenCVCameraAdapter(
            {
                BasePosition.A: runtime_settings.vision_position_a_camera_index,
                BasePosition.L: runtime_settings.vision_position_l_camera_index,
            }
        )
    else:
        base_position_images: dict[BasePosition, Path] = {}
        if runtime_settings.vision_position_a_image is not None:
            base_position_images[BasePosition.A] = runtime_settings.vision_position_a_image
        if runtime_settings.vision_position_l_image is not None:
            base_position_images[BasePosition.L] = runtime_settings.vision_position_l_image
        camera = FileCameraAdapter(base_position_images)

    from medicine_dispenser.adapters.vision.openai_provider import OpenAIResponsesVisionProvider

    primary_provider = OpenAIResponsesVisionProvider(
        model=runtime_settings.vision_primary_model,
        image_detail=runtime_settings.vision_image_detail,
    )
    fallback_provider = OpenAIResponsesVisionProvider(
        model=runtime_settings.vision_fallback_model,
        image_detail=runtime_settings.vision_image_detail,
    )
    provider = CascadingVisionProvider(
        primary=primary_provider,
        fallback=fallback_provider,
        fallback_confidence_threshold=(runtime_settings.vision_fallback_confidence_threshold),
    )
    production_medication = ProductionVisionAdapter(
        camera=camera,
        calibration=calibration,
        provider=provider,
        evidence_store=evidence_store,
        minimum_confidence=runtime_settings.vision_minimum_confidence,
    )
    # C-ID technology remains a separate open hardware decision. During M5, retain
    # deterministic identity verification while qualifying medication vision.
    hybrid = HybridVisionAdapter(identity=simulated, medication=production_medication)
    return hybrid, VisionStatusService(
        VisionStatusView(
            mode="production",
            provider=runtime_settings.vision_provider,
            primary_model=runtime_settings.vision_primary_model,
            fallback_model=runtime_settings.vision_fallback_model,
            fallback_confidence_threshold=(runtime_settings.vision_fallback_confidence_threshold),
            calibrated_medications=len(calibration.entries),
            minimum_confidence=runtime_settings.vision_minimum_confidence,
            gating_enabled=runtime_settings.vision_gating_enabled,
            identity_mode="simulated-until-cid-technology-selected",
            note=(
                "Production medication vision uses a Luna-to-GPT-5.6 cascade "
                "on low confidence or expected-content mismatch. "
                "Do not enable gating on physical "
                "dispensing until the empirical M5 validation report meets approved thresholds."
            ),
        )
    )


def _compose_device(
    runtime_settings: Settings,
) -> tuple[DevicePort, SimulationControlPort | None]:
    """Compose the M2 direct simulator, M6 firmware simulator, or real serial adapter."""

    if runtime_settings.device_mode == "simulated":
        simulated = SimulatedDeviceAdapter()
        return simulated, simulated

    if runtime_settings.device_mode == "firmware-simulator":
        firmware = FirmwareProtocolSimulator()
        firmware_transport = FirmwareSimulatorTransport(firmware)
        serial_device = SerialDeviceAdapter(
            transport=firmware_transport,
            response_timeout_seconds=runtime_settings.serial_response_timeout_seconds,
        )
        return serial_device, FirmwareSimulatorControls(firmware)

    if runtime_settings.serial_port is None:
        raise RuntimeError("SERIAL_PORT must be configured when DEVICE_MODE=serial.")
    physical_transport = PySerialTransport(
        port=runtime_settings.serial_port,
        baud_rate=runtime_settings.serial_baud_rate,
        read_timeout_seconds=runtime_settings.serial_response_timeout_seconds,
    )
    return (
        SerialDeviceAdapter(
            transport=physical_transport,
            response_timeout_seconds=runtime_settings.serial_response_timeout_seconds,
        ),
        None,
    )


def create_application(settings: Settings | None = None) -> FastAPI:
    """Compose persistence, optional simulator, application services, and API."""

    runtime_settings = settings or create_settings()
    database = Database(runtime_settings.database_path)
    # The empirical production-vision gate is the only composition-time policy
    # that needs persisted audit state. Normal startup keeps migration work in
    # the application lifespan.
    if runtime_settings.vision_gating_enabled:
        database.initialize()

    def unit_of_work_factory() -> SqliteUnitOfWork:
        return SqliteUnitOfWork(database)

    service = MedicineDispenserService(unit_of_work_factory)
    medication_plan_workflow = MedicationPlanWorkflow(unit_of_work_factory)
    preparation_projection = PreparationProjectionService(unit_of_work_factory)
    preparation_planning = PreparationPlanningService(unit_of_work_factory)
    vision, vision_status_service = _compose_vision(runtime_settings)

    device, simulation_controls = _compose_device(runtime_settings)
    clock = SimulatedClock() if runtime_settings.simulation_mode else SystemClock()
    notification = LoggingNotificationAdapter()

    vision_gate_approval = VisionGateApprovalService(unit_of_work_factory)
    if runtime_settings.vision_mode == "simulated":
        authorization_source = InspectionAuthorizationSource.SIMULATED
    elif runtime_settings.vision_gating_enabled:
        approval = vision_gate_approval.status()
        if not approval.approved:
            raise RuntimeError(
                "VISION_GATING_ENABLED requires a persisted empirical vision-gate approval. "
                "Record approval with tools/approve_vision_gate.py first."
            )
        authorization_source = InspectionAuthorizationSource.PRODUCTION_VISION
    else:
        authorization_source = InspectionAuthorizationSource.HUMAN_CONFIRMED

    development_service: SimulatorDevelopmentService | None = None
    simulated_clock_service: SimulatedDoseClockService | None = None
    loader: LoadContainerWorkflow | None = None

    pre_gate_confirmation = PreGateConfirmationService(
        unit_of_work_factory=unit_of_work_factory,
        clock=clock,
        timeout_minutes=runtime_settings.pre_gate_confirmation_timeout_minutes,
        notification=notification,
    )

    def synchronize_simulator_after_persistence() -> None:
        if development_service is not None:
            development_service.initialize_from_persistence()

    def synchronize_loader_after_persistence() -> None:
        if development_service is None:
            return
        development_service.force_handoff_state("AUTO")
        development_service.initialize_from_persistence()

    if runtime_settings.simulation_mode:
        assert isinstance(clock, SimulatedClock)

        def reset_simulation_persistent_state() -> None:
            database.reset_application_data()
            with unit_of_work_factory() as uow:
                uow.patients.save(
                    Patient(
                        patient_id=1,
                        display_name="Patient 1",
                        timezone="UTC",
                        active=True,
                    )
                )
                uow.commit()
            if loader is not None:
                loader.clear()
            clock.set(datetime.now(UTC))

        if simulation_controls is not None:
            development_service = SimulatorDevelopmentService(
                unit_of_work_factory=unit_of_work_factory,
                device=device,
                controls=simulation_controls,
                reset_persistent_state=reset_simulation_persistent_state,
            )

    loader = LoadContainerWorkflow(
        unit_of_work_factory=unit_of_work_factory,
        device=device,
        vision=vision,
        on_persistence_changed=synchronize_loader_after_persistence,
    )
    refill_workflow = RefillWorkflow(
        unit_of_work_factory=unit_of_work_factory,
        loader=loader,
    )
    scheduling = SchedulingService(unit_of_work_factory, clock)
    storage_acceptance = ContainerStorageAcceptanceWorkflow(
        unit_of_work_factory=unit_of_work_factory,
        device=device,
        vision=vision,
        clock=clock,
        horizon_hours=runtime_settings.future_dose_match_window_hours,
        authorization_source=authorization_source,
        on_persistence_changed=synchronize_simulator_after_persistence,
    )
    container_recovery = ContainerRecoveryWorkflow(
        unit_of_work_factory=unit_of_work_factory,
        device=device,
    )
    position_l_clearance = PositionLClearanceWorkflow(
        unit_of_work_factory=unit_of_work_factory,
        acceptance=storage_acceptance,
        clock=clock,
    )
    scheduled_dose_workflow = ScheduledDoseWorkflow(
        unit_of_work_factory=unit_of_work_factory,
        device=device,
        vision=vision,
        clock=clock,
        position_l_clearance=position_l_clearance,
        pre_gate_confirmation=pre_gate_confirmation,
        pre_gate_human_confirmation_required=(
            runtime_settings.pre_gate_human_confirmation_required
            and not runtime_settings.vision_gating_enabled
        ),
        inspection_authorization_source=authorization_source,
        on_persistence_changed=synchronize_simulator_after_persistence,
    )
    pickup_workflow = PickupWorkflow(
        unit_of_work_factory=unit_of_work_factory,
        device=device,
        clock=clock,
        reminder_after_minutes=runtime_settings.pickup_reminder_minutes,
        ambiguity_timeout_minutes=runtime_settings.pickup_ambiguity_timeout_minutes,
        sensing_enabled=False,
        on_persistence_changed=synchronize_simulator_after_persistence,
    )
    dose_orchestrator = DoseOrchestrator(
        unit_of_work_factory=unit_of_work_factory,
        clock=clock,
        scheduling=scheduling,
        scheduled_dose_workflow=scheduled_dose_workflow,
        pickup_workflow=pickup_workflow,
        assignment_release=AssignmentReleaseService(unit_of_work_factory, clock),
    )
    if runtime_settings.simulation_mode:
        assert isinstance(clock, SimulatedClock)
        simulated_clock_service = SimulatedDoseClockService(clock, dose_orchestrator)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        database.initialize()
        if development_service is not None:
            development_service.initialize_from_persistence()
        yield

    return create_app(
        service=service,
        settings=runtime_settings,
        development_service=development_service,
        refill_workflow=refill_workflow,
        dose_orchestrator=dose_orchestrator,
        simulated_clock_service=simulated_clock_service,
        vision_status_service=vision_status_service,
        medication_plan_workflow=medication_plan_workflow,
        preparation_projection=preparation_projection,
        preparation_planning=preparation_planning,
        storage_acceptance=storage_acceptance,
        pre_gate_confirmation=pre_gate_confirmation,
        container_recovery=container_recovery,
        lifespan=lifespan,
    )


def _parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Medicine Dispenser backend")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Initialize the production composition and database, then exit.",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> None:
    """Run the API server, or execute the non-blocking startup smoke check."""

    args = _parse_args(argv)
    settings = create_settings()
    configure_logging(settings.log_level)

    application = create_application(settings)

    logger.info("%s starting", settings.app_name)
    logger.info("Environment: %s", settings.environment)
    logger.info("Simulation mode: %s", settings.simulation_mode)
    logger.info("Device mode: %s", settings.device_mode)
    logger.info("Vision mode: %s", settings.vision_mode)

    if args.check:
        schema_version = Database(settings.database_path).initialize()
        logger.info("Database schema initialized at version %s.", schema_version)
        logger.info("Startup smoke check passed with %s API routes.", len(application.routes))
        return

    logger.info("API listening on http://%s:%s", settings.api_host, settings.api_port)
    uvicorn.run(
        application,
        host=settings.api_host,
        port=settings.api_port,
        log_level=settings.log_level.lower(),
    )


app = create_application()


if __name__ == "__main__":
    main()
