"""
Vision result model.
"""

from dataclasses import dataclass
from src.system_proto_3.models.measurement import MeasurementSession


@dataclass(slots=True)
class VisionResult:
    """
    Represents the complete result returned by the Vision Engine
    after processing a single image.
    This object is intended to remain within the Vision subsystem.
    Other parts of the application typically consume only the
    MeasurementSession.
    """

    # Parsed domain model.
    measurement_session: MeasurementSession

    # Raw JSON returned by the AI model.
    raw_json: str

    # AI model used to produce the result.
    model: str

    # Total execution time of the inference.
    processing_time_ms: int