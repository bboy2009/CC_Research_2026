"""Tests for application settings."""

from pathlib import Path

import pytest

from medicine_dispenser.config.settings import Settings


def test_default_settings() -> None:
    settings = Settings.model_validate({})

    assert settings.app_name == "Medicine Dispenser"
    assert settings.environment == "development"
    assert settings.simulation_mode is True
    assert settings.data_directory == Path("data/medicine_dispenser")
    assert settings.database_path == Path("data/medicine_dispenser/database/medicine_dispenser.db")
    assert settings.api_host == "127.0.0.1"
    assert settings.api_port == 8000
    assert settings.log_level == "INFO"


def test_environment_variable_override(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SIMULATION_MODE", "false")
    monkeypatch.setenv("ENVIRONMENT", "test")

    settings = Settings()

    assert settings.simulation_mode is False
    assert settings.environment == "test"
