"""Typed runtime settings for the Medicine Dispenser application."""

from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field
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

type DeviceMode = Literal["simulated", "firmware-simulator", "serial"]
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

    # M6 mechanical-device selection is independent from clock/UI simulation. During
    # M6, use firmware-simulator to exercise SerialDeviceAdapter without hardware.
    device_mode: DeviceMode = "simulated"
    serial_port: str | None = None
    serial_baud_rate: int = Field(default=115200, ge=1200)
    serial_response_timeout_seconds: float = Field(default=2.0, gt=0.0, le=60.0)

    api_host: str = "127.0.0.1"
    api_port: int = 8000

    log_level: LogLevel = "INFO"

    # M5 production medication-vision configuration. Mechanical simulation and
    # medication vision are intentionally independent so real vision can be qualified
    # before physical embedded hardware integration.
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

    # M6.5 scheduling/storage policy. Horizon is measured from completion of the
    # current acceptance inspection. Exactly 48 hours is eligible.
    future_dose_match_window_hours: int = Field(default=48, ge=1, le=168)
    pickup_reminder_minutes: int = Field(default=30, ge=0, le=1440)
    pickup_ambiguity_timeout_minutes: int = Field(default=120, ge=1, le=10080)
    position_l_collection_grace_minutes: int = Field(default=0, ge=0, le=1440)
    position_l_clearance_timeout_seconds: int = Field(default=120, ge=1, le=3600)
    pre_gate_confirmation_timeout_minutes: int = Field(default=15, ge=1, le=1440)
    # Until empirical production-vision validation is approved, physical release
    # requires a bounded caregiver confirmation at Base Position A.
    pre_gate_human_confirmation_required: bool = True

    @property
    def pickup_grace_period_minutes(self) -> int:
        """Historical alias; M6.5 splits collection timing from clearance execution."""
        return self.position_l_collection_grace_minutes

    vision_camera_mode: VisionCameraMode = "file"
    vision_position_a_image: Path | None = Field(
        default=None,
        validation_alias=AliasChoices("VISION_POSITION_A_IMAGE", "VISION_SLOT_A_IMAGE"),
    )
    vision_position_l_image: Path | None = Field(
        default=None,
        validation_alias=AliasChoices("VISION_POSITION_L_IMAGE", "VISION_SLOT_L_IMAGE"),
    )
    vision_position_a_camera_index: int = Field(
        default=0,
        ge=0,
        validation_alias=AliasChoices(
            "VISION_POSITION_A_CAMERA_INDEX",
            "VISION_SLOT_A_CAMERA_INDEX",
        ),
    )
    vision_position_l_camera_index: int = Field(
        default=1,
        ge=0,
        validation_alias=AliasChoices(
            "VISION_POSITION_L_CAMERA_INDEX",
            "VISION_SLOT_L_CAMERA_INDEX",
        ),
    )

    # Historical M0-M6 property aliases.
    @property
    def vision_slot_a_image(self) -> Path | None:
        return self.vision_position_a_image

    @property
    def vision_slot_l_image(self) -> Path | None:
        return self.vision_position_l_image

    @property
    def vision_slot_a_camera_index(self) -> int:
        return self.vision_position_a_camera_index

    @property
    def vision_slot_l_camera_index(self) -> int:
        return self.vision_position_l_camera_index

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )
