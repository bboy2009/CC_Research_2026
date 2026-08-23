"""Application-facing medication and compartment verification port."""

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

from medicine_dispenser.domain.enums import Station
from medicine_dispenser.domain.models import CompartmentMedication


class VerificationDecision(StrEnum):
    """Technology-independent verification decision used by workflows."""

    MATCH = "MATCH"
    MISMATCH = "MISMATCH"
    UNKNOWN = "UNKNOWN"
    AMBIGUOUS = "AMBIGUOUS"
    UNAVAILABLE = "UNAVAILABLE"


@dataclass(frozen=True, slots=True)
class DetectedMedication:
    """One provider detection mapped to a registered medication."""

    object_number: int
    medication_id: int
    pill_type: str
    confidence: float
    bounding_polygon: tuple[tuple[float, float], ...] | None = None


@dataclass(frozen=True, slots=True)
class VerificationResult:
    """Result returned by identity or medication verification."""

    decision: VerificationDecision
    evidence_reference: str | None = None
    message: str | None = None
    provider: str | None = None
    model: str | None = None
    processing_time_ms: int | None = None
    detected_medications: tuple[DetectedMedication, ...] = ()


class VisionPort(Protocol):
    """Stable application-facing verification interface.

    M3/M4 use a deterministic simulated implementation. M5 provides a
    camera/provider-backed production medication adapter without changing
    loading or scheduled-dispense workflows.
    """

    def verify_compartment_identity(
        self,
        *,
        expected_c_id: str,
        station: Station,
        image_reference: str | None = None,
    ) -> VerificationResult: ...

    def verify_medication(
        self,
        *,
        expected_contents: Sequence[CompartmentMedication],
        station: Station,
        image_reference: str | None = None,
    ) -> VerificationResult: ...
