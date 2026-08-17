"""Composition root and executable entry point for the Medicine Dispenser backend."""

import argparse
import logging
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI

from medicine_dispenser.adapters.device import SimulatedDeviceAdapter
from medicine_dispenser.api import create_app
from medicine_dispenser.application import (
    MedicineDispenserService,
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
    if runtime_settings.simulation_mode:
        simulated_device = SimulatedDeviceAdapter()
        development_service = SimulatorDevelopmentService(
            unit_of_work_factory=unit_of_work_factory,
            device=simulated_device,
            controls=simulated_device,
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
