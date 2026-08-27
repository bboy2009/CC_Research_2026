"""Production medication verification adapter for M5."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from pathlib import Path

from medicine_dispenser.adapters.vision.calibration import CalibrationCatalog
from medicine_dispenser.adapters.vision.evidence import VisionEvidenceStore
from medicine_dispenser.adapters.vision.provider import (
    MedicationVisionProvider,
    VisionProviderUnavailable,
)
from medicine_dispenser.domain.enums import BasePosition
from medicine_dispenser.domain.models import ContainerMedication
from medicine_dispenser.ports.camera_port import CameraCaptureError, CameraPort, CapturedImage
from medicine_dispenser.ports.vision_port import (
    DetectedMedication,
    VerificationDecision,
    VerificationResult,
)

_MIME_BY_EXTENSION = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}


class ProductionVisionAdapter:
    """Verify exact medication/count multisets from camera or supplied evidence images."""

    def __init__(
        self,
        *,
        camera: CameraPort,
        calibration: CalibrationCatalog,
        provider: MedicationVisionProvider,
        evidence_store: VisionEvidenceStore,
        minimum_confidence: float = 0.80,
    ) -> None:
        if not 0.0 <= minimum_confidence <= 1.0:
            raise ValueError("minimum_confidence must be between 0.0 and 1.0.")
        self._camera = camera
        self._calibration = calibration
        self._provider = provider
        self._evidence_store = evidence_store
        self._minimum_confidence = minimum_confidence

    @property
    def calibration(self) -> CalibrationCatalog:
        return self._calibration

    def verify_container_identity(
        self,
        *,
        expected_c_id: str,
        base_position: BasePosition,
        image_reference: str | None = None,
    ) -> VerificationResult:
        del expected_c_id, base_position, image_reference
        return VerificationResult(
            decision=VerificationDecision.UNKNOWN,
            message=(
                "M5 production medication vision does not claim C-ID verification. "
                "Use the configured identity adapter until the C-ID sensing technology is selected."
            ),
            provider="production-medication-vision",
        )

    def verify_medication(
        self,
        *,
        expected_contents: Sequence[ContainerMedication],
        base_position: BasePosition,
        image_reference: str | None = None,
    ) -> VerificationResult:
        expected_counts = _expected_counts(expected_contents)
        expected_ids = set(expected_counts)
        calibrated_ids = {entry.medication_id for entry in self._calibration.entries}
        missing = sorted(expected_ids - calibrated_ids)
        if missing:
            return VerificationResult(
                decision=VerificationDecision.UNKNOWN,
                message=f"Missing production calibration for medication IDs: {missing}.",
                provider="production-medication-vision",
            )

        # Send the full calibrated catalog, not only the expected types. Otherwise an
        # unexpected-but-known pill could be forced into one of the expected labels.
        references = self._calibration.references
        expected_pill_counts: dict[str, int] = {}
        for medication_id, quantity in sorted(expected_counts.items()):
            pill_type = self._calibration.pill_type_for_medication(medication_id)
            if pill_type is None:
                raise RuntimeError(f"Calibration disappeared for medication ID {medication_id}.")
            expected_pill_counts[pill_type] = quantity

        try:
            image = (
                self._read_reference(Path(image_reference), base_position)
                if image_reference is not None
                else self._camera.capture(base_position)
            )
        except (OSError, CameraCaptureError, ValueError) as error:
            return VerificationResult(
                decision=VerificationDecision.UNAVAILABLE,
                message=f"Vision image unavailable: {error}",
                provider="production-medication-vision",
            )

        try:
            inference = self._provider.identify(
                target_image=image,
                references=references,
                expected_pill_counts=expected_pill_counts,
            )
        except VisionProviderUnavailable as error:
            evidence_reference = self._evidence_store.save(
                image=image,
                expected_counts=expected_counts,
                detected=(),
                decision=VerificationDecision.UNAVAILABLE,
                inference=None,
                message=str(error),
            )
            return VerificationResult(
                decision=VerificationDecision.UNAVAILABLE,
                evidence_reference=evidence_reference,
                message=str(error),
                provider="production-medication-vision",
            )

        detected: list[DetectedMedication] = []
        unknown_types: set[str] = set()
        for item in inference.detections:
            detected_medication_id = self._calibration.medication_id_for_pill_type(item.pill_type)
            if detected_medication_id is None:
                unknown_types.add(item.pill_type)
                continue
            detected.append(
                DetectedMedication(
                    object_number=item.object_number,
                    medication_id=detected_medication_id,
                    pill_type=item.pill_type,
                    confidence=item.confidence,
                    bounding_polygon=item.bounding_polygon,
                )
            )

        detected_tuple = tuple(sorted(detected, key=lambda item: item.object_number))
        detected_counts = Counter(item.medication_id for item in detected_tuple)
        if unknown_types:
            decision = VerificationDecision.UNKNOWN
            message = f"Provider returned uncalibrated pill types: {sorted(unknown_types)}."
        elif any(item.confidence < self._minimum_confidence for item in detected_tuple):
            decision = VerificationDecision.AMBIGUOUS
            message = (
                "At least one detected pill is below the configured confidence threshold "
                f"of {self._minimum_confidence:.2f}."
            )
        elif dict(detected_counts) == expected_counts:
            decision = VerificationDecision.MATCH
            message = "Detected medication/count multiset exactly matches the expected contents."
        else:
            decision = VerificationDecision.MISMATCH
            message = (
                f"Expected {expected_counts}; detected {dict(sorted(detected_counts.items()))}."
            )

        evidence_reference = self._evidence_store.save(
            image=image,
            expected_counts=expected_counts,
            detected=detected_tuple,
            decision=decision,
            inference=inference,
            message=message,
        )
        return VerificationResult(
            decision=decision,
            evidence_reference=evidence_reference,
            message=message,
            provider=inference.provider,
            model=inference.model,
            processing_time_ms=inference.processing_time_ms,
            detected_medications=detected_tuple,
        )

    @staticmethod
    def _read_reference(path: Path, base_position: BasePosition) -> CapturedImage:
        if not path.is_file():
            raise CameraCaptureError(f"Image reference does not exist: {path}")
        extension = path.suffix.lower()
        mime_type = _MIME_BY_EXTENSION.get(extension)
        if mime_type is None:
            raise CameraCaptureError(
                f"Unsupported image-reference format {extension!r}; use JPG, PNG, or WEBP."
            )
        image_bytes = path.read_bytes()
        if not image_bytes:
            raise CameraCaptureError(f"Image reference is empty: {path}")
        return CapturedImage(
            filename=path.name,
            extension=extension,
            mime_type=mime_type,
            image_bytes=image_bytes,
            base_position=base_position,
        )


def _expected_counts(expected_contents: Sequence[ContainerMedication]) -> dict[int, int]:
    counts: Counter[int] = Counter()
    for item in expected_contents:
        counts[item.medication_id] += item.quantity
    return dict(sorted(counts.items()))
