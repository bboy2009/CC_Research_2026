"""Measurement domain models."""

from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass(slots=True)
class DetectedPill:
    """
    One pill detected in a target image.
    bounding_polygon contains normalized image coordinates:
        x = 0.0 -> left edge
        x = 1.0 -> right edge
        y = 0.0 -> top edge
        y = 1.0 -> bottom edge
    Pixel conversion occurs only when rendering an annotation.
    """

    object_number: int
    pill_type: str
    confidence: float
    bounding_polygon: list[tuple[float, float]] | None = None


@dataclass(slots=True)
class MeasurementSession:
    """
    Collection of detections associated with one target image.
    """

    image_filename: str
    created_datetime: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    detected_pills: list[DetectedPill] = field(default_factory=list)
