"""
Calibration domain models.
"""

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(slots=True)
class CalibrationImage:
    """
    One reference image for a pill type.
    """
    image_path: Path


@dataclass(slots=True)
class PillCalibration:
    """
    Complete calibration for one pill type.
    """

    code: str
    description: str
    manufacturer: str | None = None
    strength: str | None = None
    reference_images: list[CalibrationImage] = field(default_factory=list)