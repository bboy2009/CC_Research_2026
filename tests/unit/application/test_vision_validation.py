from collections.abc import Sequence
from pathlib import Path

from medicine_dispenser.application.vision_validation import (
    VisionValidationCase,
    VisionValidationRunner,
    VisionValidationThresholds,
)
from medicine_dispenser.domain.enums import Station
from medicine_dispenser.domain.models import CompartmentMedication
from medicine_dispenser.ports.vision_port import (
    DetectedMedication,
    VerificationDecision,
    VerificationResult,
)


class _ValidationVision:
    def verify_compartment_identity(
        self,
        *,
        expected_c_id: str,
        station: Station,
        image_reference: str | None = None,
    ) -> VerificationResult:
        del expected_c_id, station, image_reference
        return VerificationResult(VerificationDecision.MATCH)

    def verify_medication(
        self,
        *,
        expected_contents: Sequence[CompartmentMedication],
        station: Station,
        image_reference: str | None = None,
    ) -> VerificationResult:
        del expected_contents, station
        assert image_reference is not None
        detections: tuple[DetectedMedication, ...]
        if image_reference.endswith("case_1.jpg"):
            detections = (
                DetectedMedication(1, 101, "pill-a", 0.99),
                DetectedMedication(2, 101, "pill-a", 0.99),
            )
            return VerificationResult(
                VerificationDecision.MATCH,
                detected_medications=detections,
            )
        detections = (DetectedMedication(1, 101, "pill-a", 0.99),)
        return VerificationResult(
            VerificationDecision.MISMATCH,
            detected_medications=detections,
        )


def test_validation_metrics_and_threshold_gate() -> None:
    cases = (
        VisionValidationCase(Path("case_1.jpg"), {101: 2}),
        VisionValidationCase(Path("case_2.jpg"), {101: 2}),
    )
    report = VisionValidationRunner(_ValidationVision()).run(
        cases,
        thresholds=VisionValidationThresholds(
            minimum_whole_compartment_exact_match=0.50,
            minimum_per_medication_precision=1.0,
            minimum_per_medication_recall=0.70,
            minimum_per_medication_count_exact_rate=0.50,
        ),
    )

    assert report.total_cases == 2
    assert report.whole_compartment_exact_match_rate == 0.5
    metric = report.medication_metrics[0]
    assert metric.medication_id == 101
    assert metric.precision == 1.0
    assert metric.recall == 0.75
    assert metric.count_exact_rate == 0.5
    assert report.passes_thresholds is True
