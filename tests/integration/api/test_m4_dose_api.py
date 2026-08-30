"""M4 FastAPI wiring tests for dose workflow and simulated clock controls."""

from datetime import datetime
from pathlib import Path

from fastapi.testclient import TestClient

from medicine_dispenser.config.settings import Settings
from medicine_dispenser.main import create_application


def test_dose_workflow_and_clock_advance_routes(tmp_path: Path) -> None:
    settings = Settings.model_validate(
        {
            "environment": "test",
            "database_path": tmp_path / "m4_api.db",
            "simulation_mode": True,
        }
    )

    with TestClient(create_application(settings)) as client:
        before_response = client.get("/api/dose-workflow")
        assert before_response.status_code == 200
        before = datetime.fromisoformat(before_response.json()["now"])

        advance_response = client.post(
            "/api/development/clock/advance",
            json={"minutes": 1},
        )
        assert advance_response.status_code == 200
        after = datetime.fromisoformat(advance_response.json()["now"])

        assert (after - before).total_seconds() == 60
        overview = client.get("/api/dose-workflow").json()
        assert overview["doses"] == []
        assert overview["events"] == []
