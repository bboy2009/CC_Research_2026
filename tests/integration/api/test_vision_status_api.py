from pathlib import Path

from fastapi.testclient import TestClient

from medicine_dispenser.config.settings import Settings
from medicine_dispenser.main import create_application


def test_simulated_vision_status_is_visible_without_provider_configuration(tmp_path: Path) -> None:
    settings = Settings.model_validate(
        {
            "environment": "test",
            "database_path": tmp_path / "vision_status.db",
            "simulation_mode": True,
            "vision_mode": "simulated",
        }
    )

    with TestClient(create_application(settings)) as client:
        response = client.get("/api/vision/status")

    assert response.status_code == 200
    assert response.json() == {
        "mode": "simulated",
        "provider": "simulated",
        "primary_model": None,
        "fallback_model": None,
        "fallback_confidence_threshold": None,
        "calibrated_medications": 0,
        "minimum_confidence": None,
        "gating_enabled": False,
        "identity_mode": "simulated",
        "note": "Deterministic M3/M4 vision adapter.",
    }
