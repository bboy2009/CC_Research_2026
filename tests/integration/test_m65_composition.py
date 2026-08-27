from pathlib import Path

from fastapi.testclient import TestClient

from medicine_dispenser.config.settings import Settings
from medicine_dispenser.main import create_application


def test_pre_gate_confirmation_defaults_enabled() -> None:
    settings = Settings.model_validate({})
    assert settings.pre_gate_human_confirmation_required is True


def test_non_simulation_composes_m65_workflows(tmp_path: Path) -> None:
    settings = Settings.model_validate(
        {
            "environment": "test",
            "database_path": tmp_path / "non-sim.db",
            "simulation_mode": False,
            "device_mode": "simulated",
            "vision_mode": "simulated",
            "pre_gate_human_confirmation_required": True,
        }
    )
    app = create_application(settings)
    with TestClient(app) as client:
        assert client.get("/api/health").status_code == 200
        assert client.get("/api/dose-workflow").status_code == 200
        assert client.get("/api/pre-gate-confirmations").status_code == 200
        # Development controls stay unavailable outside simulation mode.
        assert client.post("/api/development/home").status_code == 404
