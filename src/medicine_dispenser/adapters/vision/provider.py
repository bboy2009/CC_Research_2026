"""Provider contract for medication-image inference."""

from collections.abc import Mapping, Sequence
from typing import Protocol

from medicine_dispenser.adapters.vision.models import (
    CalibrationReference,
    ProviderInference,
)
from medicine_dispenser.ports.camera_port import CapturedImage


class VisionProviderError(RuntimeError):
    """Base provider/inference error."""


class VisionProviderUnavailable(VisionProviderError):
    """Provider could not be reached or could not execute the request."""


class MedicationVisionProvider(Protocol):
    def identify(
        self,
        *,
        target_image: CapturedImage,
        references: Sequence[CalibrationReference],
        expected_pill_counts: Mapping[str, int],
    ) -> ProviderInference: ...
