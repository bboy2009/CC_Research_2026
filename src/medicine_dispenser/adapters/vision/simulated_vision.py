"""Deterministic verification adapter for M3 loading/refill workflows."""

from collections.abc import Sequence

from medicine_dispenser.domain.enums import BasePosition
from medicine_dispenser.domain.models import ContainerMedication
from medicine_dispenser.ports.vision_port import (
    DetectedMedication,
    VerificationDecision,
    VerificationResult,
)


class SimulatedVisionAdapter:
    """Return configurable deterministic verification outcomes."""

    def __init__(self) -> None:
        self._identity_decision = VerificationDecision.MATCH
        self._medication_decision = VerificationDecision.MATCH

    def configure(
        self,
        *,
        identity: VerificationDecision | None = None,
        medication: VerificationDecision | None = None,
    ) -> None:
        """Configure future deterministic decisions for development/tests."""

        if identity is not None:
            self._identity_decision = identity
        if medication is not None:
            self._medication_decision = medication

    def verify_container_identity(
        self,
        *,
        expected_c_id: str,
        base_position: BasePosition,
        image_reference: str | None = None,
    ) -> VerificationResult:
        del image_reference
        return VerificationResult(
            decision=self._identity_decision,
            evidence_reference=f"simulated://identity/{base_position.value}/{expected_c_id}",
            message=f"Simulated identity verification: {self._identity_decision.value}",
        )

    def verify_medication(
        self,
        *,
        expected_contents: Sequence[ContainerMedication],
        base_position: BasePosition,
        image_reference: str | None = None,
    ) -> VerificationResult:
        del image_reference
        content_summary = ",".join(
            f"{item.medication_id}x{item.quantity}" for item in expected_contents
        )
        detections: list[DetectedMedication] = []
        if self._medication_decision is VerificationDecision.MATCH:
            object_number = 1
            for item in expected_contents:
                for _ in range(item.quantity):
                    detections.append(
                        DetectedMedication(
                            object_number=object_number,
                            medication_id=item.medication_id,
                            pill_type=f"medication-{item.medication_id}",
                            confidence=1.0,
                        )
                    )
                    object_number += 1
        return VerificationResult(
            decision=self._medication_decision,
            evidence_reference=f"simulated://medication/{base_position.value}/{content_summary}",
            message=f"Simulated medication verification: {self._medication_decision.value}",
            detected_medications=tuple(detections),
        )
