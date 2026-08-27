"""Vision/verification adapter implementations.

Provider SDKs are imported lazily so simulator/test compositions do not require the
OpenAI package merely to import the adapter package. This preserves the hexagonal
boundary: provider dependencies are only needed when production vision is composed.
"""

from medicine_dispenser.adapters.vision.calibration import (
    CalibrationCatalog,
    CalibrationError,
    MedicationCalibration,
)
from medicine_dispenser.adapters.vision.cascading_provider import CascadingVisionProvider
from medicine_dispenser.adapters.vision.evidence import VisionEvidenceStore
from medicine_dispenser.adapters.vision.hybrid_vision import HybridVisionAdapter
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


def __getattr__(name: str) -> object:
    if name == "OpenAIResponsesVisionProvider":
        from medicine_dispenser.adapters.vision.openai_provider import OpenAIResponsesVisionProvider

        return OpenAIResponsesVisionProvider
    raise AttributeError(name)
