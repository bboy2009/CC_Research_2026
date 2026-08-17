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


@dataclass(frozen=True, slots=True)
class VerificationResult:
    """Result returned by identity or medication verification."""

    decision: VerificationDecision
    evidence_reference: str | None = None
    message: str | None = None


class VisionPort(Protocol):
    """Stable application-facing verification interface.

    M3 uses a simulated implementation. M5 can replace that implementation with
    a camera/provider-backed adapter without changing loading/refill workflows.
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
