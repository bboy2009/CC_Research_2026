"""Compose independently replaceable identity and medication verification adapters."""

from collections.abc import Sequence

from medicine_dispenser.domain.enums import Station
from medicine_dispenser.domain.models import CompartmentMedication
from medicine_dispenser.ports.vision_port import VerificationResult, VisionPort


class HybridVisionAdapter:
    """Use one VisionPort for C-ID identity and another for medication verification."""

    def __init__(self, *, identity: VisionPort, medication: VisionPort) -> None:
        self._identity = identity
        self._medication = medication

    def verify_compartment_identity(
        self,
        *,
        expected_c_id: str,
        station: Station,
        image_reference: str | None = None,
    ) -> VerificationResult:
        return self._identity.verify_compartment_identity(
            expected_c_id=expected_c_id,
            station=station,
            image_reference=image_reference,
        )

    def verify_medication(
        self,
        *,
        expected_contents: Sequence[CompartmentMedication],
        station: Station,
        image_reference: str | None = None,
    ) -> VerificationResult:
        return self._medication.verify_medication(
            expected_contents=expected_contents,
            station=station,
            image_reference=image_reference,
        )
