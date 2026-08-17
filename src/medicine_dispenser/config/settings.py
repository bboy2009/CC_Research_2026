"""Typed runtime settings for the Medicine Dispenser application."""

from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

type EnvironmentName = Literal[
    "development",
    "test",
    "production",
]

type LogLevel = Literal[
    "DEBUG",
    "INFO",
    "WARNING",
    "ERROR",
    "CRITICAL",
]


class Settings(BaseSettings):
    """Validated application settings.

    Values may be overridden with environment variables or a local `.env` file.
    """

    app_name: str = "Medicine Dispenser"
    environment: EnvironmentName = "development"

    data_directory: Path = Path("data/medicine_dispenser")
    database_path: Path = Path("data/medicine_dispenser/database/medicine_dispenser.db")

    simulation_mode: bool = True

    api_host: str = "127.0.0.1"
    api_port: int = 8000

    log_level: LogLevel = "INFO"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )
