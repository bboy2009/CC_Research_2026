"""Calibration domain models."""

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(slots=True)
class CalibrationImage:
    image_path: Path


@dataclass(slots=True)
class PillCalibration:
    pill_type: str
    description: str
    manufacturer: str | None = None
    strength: str | None = None
    reference_images: list[CalibrationImage] = field(default_factory=list)
