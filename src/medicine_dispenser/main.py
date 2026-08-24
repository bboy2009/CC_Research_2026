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
from medicine_dispenser.adapters.clock import SimulatedClock
from medicine_dispenser.adapters.device import (
    FirmwareProtocolSimulator,
    FirmwareSimulatorControls,
    FirmwareSimulatorTransport,
    PySerialTransport,
    SerialDeviceAdapter,
    SimulatedDeviceAdapter,
)
from medicine_dispenser.adapters.vision import (
    CalibrationCatalog,
    CascadingVisionProvider,
    HybridVisionAdapter,
    OpenAIResponsesVisionProvider,
    ProductionVisionAdapter,
    SimulatedVisionAdapter,
    VisionEvidenceStore,
)
from medicine_dispenser.api import create_app
from medicine_dispenser.application import (
    DoseOrchestrator,
    LoadCompartmentWorkflow,
    MedicineDispenserService,
    PickupWorkflow,
    RefillWorkflow,
    ScheduledDoseWorkflow,
    SchedulingService,
    SimulatedDoseClockService,
    SimulatorDevelopmentService,
    VisionStatusService,
    VisionStatusView,
)
from medicine_dispenser.config.logging_config import configure_logging
from medicine_dispenser.config.settings import Settings
from medicine_dispenser.domain.enums import Station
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
                Station.A: runtime_settings.vision_slot_a_camera_index,
                Station.L: runtime_settings.vision_slot_l_camera_index,
            }
        )
    else:
        station_images: dict[Station, Path] = {}
        if runtime_settings.vision_slot_a_image is not None:
            station_images[Station.A] = runtime_settings.vision_slot_a_image
        if runtime_settings.vision_slot_l_image is not None:
            station_images[Station.L] = runtime_settings.vision_slot_l_image
        camera = FileCameraAdapter(station_images)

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

    def unit_of_work_factory() -> SqliteUnitOfWork:
        return SqliteUnitOfWork(database)

    service = MedicineDispenserService(unit_of_work_factory)
    vision, vision_status_service = _compose_vision(runtime_settings)

    development_service: SimulatorDevelopmentService | None = None
    refill_workflow: RefillWorkflow | None = None
    dose_orchestrator: DoseOrchestrator | None = None
    simulated_clock_service: SimulatedDoseClockService | None = None
    if runtime_settings.simulation_mode:
        device, simulation_controls = _compose_device(runtime_settings)
        simulated_clock = SimulatedClock()
        loader: LoadCompartmentWorkflow | None = None

        def reset_simulation_persistent_state() -> None:
            database.reset_application_data()
            if loader is not None:
                loader.clear()
            simulated_clock.set(datetime.now(UTC))

        if simulation_controls is not None:
            development_service = SimulatorDevelopmentService(
                unit_of_work_factory=unit_of_work_factory,
                device=device,
                controls=simulation_controls,
                reset_persistent_state=reset_simulation_persistent_state,
            )

        def synchronize_simulator_after_persistence() -> None:
            if development_service is not None:
                development_service.initialize_from_persistence()

        def synchronize_loader_after_persistence() -> None:
            if development_service is None:
                return
            development_service.force_handoff_state("AUTO")
            development_service.initialize_from_persistence()

        loader = LoadCompartmentWorkflow(
            unit_of_work_factory=unit_of_work_factory,
            device=device,
            vision=vision,
            on_persistence_changed=synchronize_loader_after_persistence,
        )
        refill_workflow = RefillWorkflow(
            unit_of_work_factory=unit_of_work_factory,
            loader=loader,
        )

        scheduling = SchedulingService(unit_of_work_factory, simulated_clock)
        scheduled_dose_workflow = ScheduledDoseWorkflow(
            unit_of_work_factory=unit_of_work_factory,
            device=device,
            vision=vision,
            clock=simulated_clock,
            on_persistence_changed=synchronize_simulator_after_persistence,
        )
        pickup_workflow = PickupWorkflow(
            unit_of_work_factory=unit_of_work_factory,
            device=device,
            clock=simulated_clock,
            on_persistence_changed=synchronize_simulator_after_persistence,
        )
        dose_orchestrator = DoseOrchestrator(
            unit_of_work_factory=unit_of_work_factory,
            clock=simulated_clock,
            scheduling=scheduling,
            scheduled_dose_workflow=scheduled_dose_workflow,
            pickup_workflow=pickup_workflow,
        )
        simulated_clock_service = SimulatedDoseClockService(
            simulated_clock,
            dose_orchestrator,
        )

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
