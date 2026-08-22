"""Composition root and executable entry point for the Medicine Dispenser backend."""

import argparse
import logging
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from datetime import UTC, datetime

import uvicorn
from fastapi import FastAPI

from medicine_dispenser.adapters.clock import SimulatedClock
from medicine_dispenser.adapters.device import SimulatedDeviceAdapter
from medicine_dispenser.adapters.vision import SimulatedVisionAdapter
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
)
from medicine_dispenser.config.logging_config import configure_logging
from medicine_dispenser.config.settings import Settings
from medicine_dispenser.persistence import Database, SqliteUnitOfWork

logger = logging.getLogger(__name__)


def create_settings() -> Settings:
    """Create validated runtime settings."""

    return Settings()


def create_application(settings: Settings | None = None) -> FastAPI:
    """Compose persistence, optional simulator, application services, and API."""

    runtime_settings = settings or create_settings()
    database = Database(runtime_settings.database_path)

    def unit_of_work_factory() -> SqliteUnitOfWork:
        return SqliteUnitOfWork(database)

    service = MedicineDispenserService(unit_of_work_factory)

    development_service: SimulatorDevelopmentService | None = None
    refill_workflow: RefillWorkflow | None = None
    dose_orchestrator: DoseOrchestrator | None = None
    simulated_clock_service: SimulatedDoseClockService | None = None
    if runtime_settings.simulation_mode:
        simulated_device = SimulatedDeviceAdapter()
        simulated_vision = SimulatedVisionAdapter()
        simulated_clock = SimulatedClock()
        loader: LoadCompartmentWorkflow | None = None

        def reset_simulation_persistent_state() -> None:
            database.reset_application_data()
            if loader is not None:
                loader.clear()
            simulated_clock.set(datetime.now(UTC))

        development_service = SimulatorDevelopmentService(
            unit_of_work_factory=unit_of_work_factory,
            device=simulated_device,
            controls=simulated_device,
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
            device=simulated_device,
            vision=simulated_vision,
            on_persistence_changed=synchronize_loader_after_persistence,
        )
        refill_workflow = RefillWorkflow(
            unit_of_work_factory=unit_of_work_factory,
            loader=loader,
        )

        scheduling = SchedulingService(unit_of_work_factory, simulated_clock)
        scheduled_dose_workflow = ScheduledDoseWorkflow(
            unit_of_work_factory=unit_of_work_factory,
            device=simulated_device,
            vision=simulated_vision,
            clock=simulated_clock,
            on_persistence_changed=synchronize_simulator_after_persistence,
        )
        pickup_workflow = PickupWorkflow(
            unit_of_work_factory=unit_of_work_factory,
            device=simulated_device,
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
