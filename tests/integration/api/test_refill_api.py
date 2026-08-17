"""M3 refill API and real application-composition test."""

from pathlib import Path

from fastapi.testclient import TestClient

from medicine_dispenser.config.settings import Settings
from medicine_dispenser.main import create_application


def test_refill_api_guides_simulated_station_l_load(tmp_path: Path) -> None:
    settings = Settings.model_validate(
        {
            "environment": "test",
            "database_path": tmp_path / "api.db",
            "simulation_mode": True,
        }
    )
    app = create_application(settings)

    with TestClient(app) as client:
        assert client.post("/api/development/home").status_code == 200
        assert (
            client.post(
                "/api/medications",
                json={
                    "medication_id": 1,
                    "name": "Medication A",
                    "strength": "10 mg",
                    "description": None,
                    "active": True,
                },
            ).status_code
            == 201
        )

        started = client.post(
            "/api/refill/start",
            json={
                "compartment_id": "C-9",
                "contents": [{"medication_id": 1, "quantity": 2}],
            },
        )
        assert started.status_code == 200
        assert started.json()["phase"] == "WAITING_FOR_INSERTION"

        assert (
            client.post(
                "/api/development/handoff",
                json={"state": "FULLY_PRESENT"},
            ).status_code
            == 200
        )
        observed = client.post("/api/refill/observe-insertion")
        assert observed.status_code == 200
        assert observed.json()["phase"] == "INSERTION_DETECTED"

        verified = client.post("/api/refill/verify")
        assert verified.status_code == 200
        assert verified.json()["phase"] == "COMPLETED"

        compartment = client.get("/api/compartments/C-9")
        assert compartment.status_code == 200
        payload = compartment.json()
        assert payload["lifecycle"] == "VERIFIED"
        assert payload["contents"] == [{"medication_id": 1, "quantity": 2}]
