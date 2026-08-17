"""Deterministic verification adapter for M3 loading/refill workflows."""

from collections.abc import Sequence

from medicine_dispenser.domain.enums import Station
from medicine_dispenser.domain.models import CompartmentMedication
from medicine_dispenser.ports.vision_port import VerificationDecision, VerificationResult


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

    def verify_compartment_identity(
        self,
        *,
        expected_c_id: str,
        station: Station,
        image_reference: str | None = None,
    ) -> VerificationResult:
        del image_reference
        return VerificationResult(
            decision=self._identity_decision,
            evidence_reference=f"simulated://identity/{station.value}/{expected_c_id}",
            message=f"Simulated identity verification: {self._identity_decision.value}",
        )

    def verify_medication(
        self,
        *,
        expected_contents: Sequence[CompartmentMedication],
        station: Station,
        image_reference: str | None = None,
    ) -> VerificationResult:
        del image_reference
        content_summary = ",".join(
            f"{item.medication_id}x{item.quantity}" for item in expected_contents
        )
        return VerificationResult(
            decision=self._medication_decision,
            evidence_reference=f"simulated://medication/{station.value}/{content_summary}",
            message=f"Simulated medication verification: {self._medication_decision.value}",
        )
