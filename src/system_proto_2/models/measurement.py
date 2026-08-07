"""
Measurement domain models.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime


@dataclass(slots=True)
class DetectedPill:
    """
    Represents one pill detected in an image.
    """

    # Sequential object number assigned by the Vision model.
    object_number: int

    # Pill code returned by the Vision model.
    pill_code: str

    # Confidence score returned by the model.
    confidence: float

    # Polygon describing the estimated outline of the pill.
    bounding_polygon: list[tuple[int, int]] | None = None


@dataclass(slots=True)
class MeasurementSession:
    """
    Represents the result of processing one image.
    """

    # Original image filename.
    image_filename: str

    # Time the measurement session was created.
    created_datetime: datetime = field(default_factory=datetime.utcnow)

    # Pills detected in the image.
    detected_pills: list[DetectedPill] = field(default_factory=list)