"""Calibration set model."""

from dataclasses import dataclass, field
from src.system_proto_3.models.pill import PillType
from src.system_proto_3.models.reference_image import LabeledReferenceImage


@dataclass(slots=True)
class CalibrationSet:
    """Complete calibration loaded for one experiment/run."""

    pill_types: list[PillType] = field(default_factory=list)
    reference_images: list[LabeledReferenceImage] = field(default_factory=list)
