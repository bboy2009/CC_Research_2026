"""API tests for M2 development-mode simulator controls."""

from pathlib import Path

from fastapi.testclient import TestClient

from medicine_dispenser.adapters.device import SimulatedDeviceAdapter
from medicine_dispenser.api import create_app
from medicine_dispenser.application import (
    MedicineDispenserService,
    SimulatorDevelopmentService,
)
from medicine_dispenser.config.settings import Settings
from medicine_dispenser.persistence import Database, SqliteUnitOfWork


def _client(tmp_path: Path) -> TestClient:
    database_path = tmp_path / "m2-api.db"
    database = Database(database_path)
    database.initialize()

    def unit_of_work_factory() -> SqliteUnitOfWork:
        return SqliteUnitOfWork(database)

    device = SimulatedDeviceAdapter()
    development_service = SimulatorDevelopmentService(
        unit_of_work_factory=unit_of_work_factory,
        device=device,
        controls=device,
    )
    development_service.initialize_from_persistence()
    service = MedicineDispenserService(unit_of_work_factory)
    settings = Settings.model_validate(
        {
            "environment": "test",
            "database_path": database_path,
            "simulation_mode": True,
        }
    )
    return TestClient(
        create_app(
            service=service,
            settings=settings,
            development_service=development_service,
        )
    )


def test_development_controls_update_device_and_carousel_api(tmp_path: Path) -> None:
    client = _client(tmp_path)

    home = client.post("/api/development/home")
    assert home.status_code == 200
    assert home.json()["state"] == "READY"

    inserted = client.post(
        "/api/development/insert",
        json={"compartment_id": "C-8"},
    )
    assert inserted.status_code == 200
    assert inserted.json()["station_l_compartment_id"] == "C-8"

    carousel = client.get("/api/carousel").json()
    position_twelve = next(item for item in carousel["positions"] if item["position"] == 12)
    assert position_twelve["compartment_id"] == "C-8"
    assert position_twelve["station"] == "L"

    fault = client.post(
        "/api/development/fault",
        json={"fault": "PARTIAL_REMOVAL"},
    )
    assert fault.status_code == 200
    assert fault.json()["station_l_state"] == "UNSAFE_PARTIAL"

    blocked = client.post(
        "/api/development/move",
        json={"position": 1, "station": "A"},
    )
    assert blocked.status_code == 409

    recovered = client.post("/api/development/recover")
    assert recovered.status_code == 200
    assert recovered.json()["active_fault"] is None

    device = client.get("/api/device").json()
    assert device["state"] == "READY"
    assert device["installed_compartments"] == 1
