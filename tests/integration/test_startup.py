"""Integration tests for production composition and startup initialization."""

from pathlib import Path

from fastapi.testclient import TestClient

from medicine_dispenser.config.settings import Settings
from medicine_dispenser.main import create_application
from medicine_dispenser.persistence import Database


def test_application_lifespan_initializes_database_once_at_startup(tmp_path: Path) -> None:
    database_path = tmp_path / "startup.db"
    settings = Settings.model_validate(
        {
            "environment": "test",
            "database_path": database_path,
            "simulation_mode": True,
        }
    )
    database = Database(database_path)

    assert database.schema_version() == 0

    application = create_application(settings)
    assert database.schema_version() == 0

    with TestClient(application) as client:
        assert database.schema_version() == 1
        response = client.get("/api/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}

    assert database.schema_version() == 1
