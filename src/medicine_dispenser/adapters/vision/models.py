"""Provider-neutral M5 vision models kept outside the product domain."""

from dataclasses import dataclass

from medicine_dispenser.ports.camera_port import CapturedImage


@dataclass(frozen=True, slots=True)
class CalibrationReference:
    medication_id: int
    pill_type: str
    description: str
    image: CapturedImage


@dataclass(frozen=True, slots=True)
class ProviderDetection:
    object_number: int
    pill_type: str
    confidence: float
    bounding_polygon: tuple[tuple[float, float], ...] | None = None


@dataclass(frozen=True, slots=True)
class ProviderInference:
    provider: str
    model: str
    detections: tuple[ProviderDetection, ...]
    raw_json: str
    processing_time_ms: int
