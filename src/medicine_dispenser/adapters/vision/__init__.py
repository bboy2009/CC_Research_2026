"""Vision/verification adapter implementations."""

from medicine_dispenser.adapters.vision.calibration import (
    CalibrationCatalog,
    CalibrationError,
    MedicationCalibration,
)
from medicine_dispenser.adapters.vision.cascading_provider import CascadingVisionProvider
from medicine_dispenser.adapters.vision.evidence import VisionEvidenceStore
from medicine_dispenser.adapters.vision.hybrid_vision import HybridVisionAdapter
from medicine_dispenser.adapters.vision.openai_provider import OpenAIResponsesVisionProvider
from medicine_dispenser.adapters.vision.production_vision import ProductionVisionAdapter
from medicine_dispenser.adapters.vision.simulated_vision import SimulatedVisionAdapter

__all__ = [
    "CalibrationCatalog",
    "CalibrationError",
    "CascadingVisionProvider",
    "HybridVisionAdapter",
    "MedicationCalibration",
    "OpenAIResponsesVisionProvider",
    "ProductionVisionAdapter",
    "SimulatedVisionAdapter",
    "VisionEvidenceStore",
]
