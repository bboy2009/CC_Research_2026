"""Typed runtime settings for the Medicine Dispenser application."""

from pathlib import Path
from typing import Literal

from pydantic import Field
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

type VisionMode = Literal["simulated", "production"]
type VisionProviderName = Literal["openai"]
type VisionCameraMode = Literal["file", "opencv"]
type VisionImageDetail = Literal["low", "auto", "high"]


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

    # M5 production medication-vision configuration. Mechanical simulation and
    # medication vision are intentionally independent so real vision can be qualified
    # against the V4b simulator before M6/M7 hardware integration.
    vision_mode: VisionMode = "simulated"
    vision_provider: VisionProviderName = "openai"
    vision_primary_model: str = "gpt-5.6-luna"
    vision_fallback_model: str = "gpt-5.6"
    vision_fallback_confidence_threshold: float = Field(default=0.85, ge=0.0, le=1.0)
    vision_image_detail: VisionImageDetail = "high"
    vision_minimum_confidence: float = Field(default=0.80, ge=0.0, le=1.0)
    vision_gating_enabled: bool = False
    vision_calibration_directory: Path = Path("data/medicine_dispenser/vision/calibration")
    vision_evidence_directory: Path = Path("data/medicine_dispenser/vision/evidence")
    vision_generate_annotations: bool = True

    vision_camera_mode: VisionCameraMode = "file"
    vision_slot_a_image: Path | None = None
    vision_slot_l_image: Path | None = None
    vision_slot_a_camera_index: int = Field(default=0, ge=0)
    vision_slot_l_camera_index: int = Field(default=1, ge=0)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )
