"""PrototypeDesignV4 debug-control API tests."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from medicine_dispenser.adapters.device import SimulatedDeviceAdapter
from medicine_dispenser.api import create_app
from medicine_dispenser.application import MedicineDispenserService, SimulatorDevelopmentService
from medicine_dispenser.config.settings import Settings
from medicine_dispenser.persistence import Database, SqliteUnitOfWork


def test_v4_home_and_thirty_degree_debug_rotation(tmp_path: Path) -> None:
    database = Database(tmp_path / "v4_api.db")
    service = MedicineDispenserService(lambda: SqliteUnitOfWork(database))
    device = SimulatedDeviceAdapter()
    development = SimulatorDevelopmentService(
        unit_of_work_factory=lambda: SqliteUnitOfWork(database),
        device=device,
        controls=device,
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        database.initialize()
        development.initialize_from_persistence()
        yield

    app = create_app(
        service=service,
        settings=Settings(_env_file=None, simulation_mode=True),  # type: ignore[call-arg]
        development_service=development,
        lifespan=lifespan,
    )

    with TestClient(app) as client:
        home = client.post("/api/development/home")
        assert home.status_code == 200
        assert home.json()["position_at_slot_l"] == 1

        clockwise = client.post("/api/development/rotate/cw")
        assert clockwise.status_code == 200
        assert clockwise.json()["position_at_slot_l"] == 2

        counter_clockwise = client.post("/api/development/rotate/ccw")
        assert counter_clockwise.status_code == 200
        assert counter_clockwise.json()["position_at_slot_l"] == 1
