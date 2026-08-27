"""Compose independently replaceable identity and medication verification adapters."""

from collections.abc import Sequence

from medicine_dispenser.domain.enums import BasePosition
from medicine_dispenser.domain.models import ContainerMedication
from medicine_dispenser.ports.vision_port import VerificationResult, VisionPort


class HybridVisionAdapter:
    """Use one VisionPort for C-ID identity and another for medication verification."""

    def __init__(self, *, identity: VisionPort, medication: VisionPort) -> None:
        self._identity = identity
        self._medication = medication

    def verify_container_identity(
        self,
        *,
        expected_c_id: str,
        base_position: BasePosition,
        image_reference: str | None = None,
    ) -> VerificationResult:
        return self._identity.verify_container_identity(
            expected_c_id=expected_c_id,
            base_position=base_position,
            image_reference=image_reference,
        )

    def verify_medication(
        self,
        *,
        expected_contents: Sequence[ContainerMedication],
        base_position: BasePosition,
        image_reference: str | None = None,
    ) -> VerificationResult:
        return self._medication.verify_medication(
            expected_contents=expected_contents,
            base_position=base_position,
            image_reference=image_reference,
        )
