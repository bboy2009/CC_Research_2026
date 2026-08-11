"""
Calibration set model.
"""

from dataclasses import dataclass, field
from src.system_proto_2.models.image_data import ImageData
from src.system_proto_2.models.pill import PillType


@dataclass(slots=True)
class CalibrationSet:
    """
    Represents the complete calibration currently loaded into the Vision system.
    """

    pill_types: list[PillType] = field(default_factory=list)
    reference_images: list[ImageData] = field(default_factory=list)