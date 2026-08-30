"""API tests for development-mode simulator controls."""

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
        reset_persistent_state=database.reset_application_data,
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

    initial = client.get("/api/development/status")
    assert initial.status_code == 200
    assert initial.json()["state"] == "READY"
    assert initial.json()["homed"] is True
    assert initial.json()["slot_at_position_l"] == 1

    home = client.post("/api/development/home")
    assert home.status_code == 200
    assert home.json()["state"] == "READY"

    inserted = client.post(
        "/api/development/insert",
        json={"container_id": "C-8"},
    )
    assert inserted.status_code == 200
    assert inserted.json()["position_l_container_id"] is None
    assert inserted.json()["position_l_state"] == "EMPTY"
    assert inserted.json()["slot_at_position_l"] == 2

    carousel = client.get("/api/carousel").json()
    position_one = next(item for item in carousel["slots"] if item["slot"] == 1)
    assert position_one["container_id"] == "C-8"
    assert position_one["base_position"] == "K"

    fault = client.post(
        "/api/development/fault",
        json={"fault": "PARTIAL_REMOVAL"},
    )
    assert fault.status_code == 200
    assert fault.json()["position_l_state"] == "UNSAFE_PARTIAL"

    blocked = client.post(
        "/api/development/move",
        json={"slot": 1, "base_position": "A"},
    )
    assert blocked.status_code == 409

    recovered = client.post("/api/development/recover")
    assert recovered.status_code == 200
    assert recovered.json()["active_fault"] is None

    device = client.get("/api/device").json()
    assert device["state"] == "READY"
    assert device["installed_containers"] == 1


def test_development_reset_clears_database_and_returns_home(tmp_path: Path) -> None:
    client = _client(tmp_path)
    client.post("/api/development/home")
    client.post("/api/development/insert", json={"container_id": "C-1"})

    reset = client.post("/api/development/reset")

    assert reset.status_code == 200
    payload = reset.json()
    assert payload["state"] == "READY"
    assert payload["homed"] is True
    assert payload["slot_at_position_l"] == 1
    assert payload["position_l_state"] == "EMPTY"

    carousel = client.get("/api/carousel").json()
    assert carousel["installed_count"] == 0
    assert carousel["slot_at_position_l"] == 1
    assert all(item["container_id"] is None for item in carousel["slots"])

    assert client.get("/api/medications").json() == []
    assert client.get("/api/schedules").json() == []
    assert client.get("/api/alerts").json() == []
