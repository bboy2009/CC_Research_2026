from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from pathlib import Path

from medicine_dispenser.adapters.vision.calibration import CalibrationCatalog
from medicine_dispenser.adapters.vision.evidence import VisionEvidenceStore
from medicine_dispenser.adapters.vision.models import (
    CalibrationReference,
    ProviderDetection,
    ProviderInference,
)
from medicine_dispenser.adapters.vision.production_vision import ProductionVisionAdapter
from medicine_dispenser.adapters.vision.provider import VisionProviderUnavailable
from medicine_dispenser.domain.enums import BasePosition
from medicine_dispenser.domain.models import CompartmentMedication
from medicine_dispenser.ports.camera_port import CapturedImage
from medicine_dispenser.ports.vision_port import VerificationDecision


class _Camera:
    def capture(self, base_position: BasePosition) -> CapturedImage:
        return CapturedImage(
            filename="target.jpg",
            extension=".jpg",
            mime_type="image/jpeg",
            image_bytes=b"target-image",
            base_position=base_position,
        )


class _Provider:
    def __init__(self, detections: tuple[ProviderDetection, ...]) -> None:
        self._detections = detections

    def identify(
        self,
        *,
        target_image: CapturedImage,
        references: Sequence[CalibrationReference],
        expected_pill_counts: Mapping[str, int],
    ) -> ProviderInference:
        del target_image, references, expected_pill_counts
        return ProviderInference(
            provider="fixture",
            model="fixture-model",
            detections=self._detections,
            raw_json="{}",
            processing_time_ms=12,
        )


class _UnavailableProvider:
    def identify(
        self,
        *,
        target_image: CapturedImage,
        references: Sequence[CalibrationReference],
        expected_pill_counts: Mapping[str, int],
    ) -> ProviderInference:
        del target_image, references, expected_pill_counts
        raise VisionProviderUnavailable("provider offline")


def _catalog(tmp_path: Path) -> CalibrationCatalog:
    for medication_id, pill_type in ((101, "pill-a"), (202, "pill-b")):
        folder = tmp_path / "calibration" / pill_type
        folder.mkdir(parents=True)
        (folder / "reference.jpg").write_bytes(b"reference")
        (folder / "medication.json").write_text(
            json.dumps(
                {
                    "medication_id": medication_id,
                    "pill_type": pill_type,
                    "description": pill_type,
                    "reference_images": ["reference.jpg"],
                }
            ),
            encoding="utf-8",
        )
    return CalibrationCatalog.load(tmp_path / "calibration")


def _expected() -> tuple[CompartmentMedication, ...]:
    return (
        CompartmentMedication("C-1", 101, 2),
        CompartmentMedication("C-1", 202, 1),
    )


def test_exact_combined_multiset_is_match_and_evidence_is_persisted(tmp_path: Path) -> None:
    provider = _Provider(
        (
            ProviderDetection(1, "pill-a", 0.98),
            ProviderDetection(2, "pill-a", 0.96),
            ProviderDetection(3, "pill-b", 0.99),
        )
    )
    adapter = ProductionVisionAdapter(
        camera=_Camera(),
        calibration=_catalog(tmp_path),
        provider=provider,
        evidence_store=VisionEvidenceStore(tmp_path / "evidence", generate_annotation=False),
        minimum_confidence=0.80,
    )

    result = adapter.verify_medication(expected_contents=_expected(), base_position=BasePosition.A)

    assert result.decision is VerificationDecision.MATCH
    assert len(result.detected_medications) == 3
    assert result.evidence_reference is not None
    evidence = Path(result.evidence_reference)
    assert (evidence / "target.jpg").is_file()
    assert (evidence / "inspection.json").is_file()


def test_low_confidence_becomes_ambiguous_even_when_counts_match(tmp_path: Path) -> None:
    adapter = ProductionVisionAdapter(
        camera=_Camera(),
        calibration=_catalog(tmp_path),
        provider=_Provider(
            (
                ProviderDetection(1, "pill-a", 0.99),
                ProviderDetection(2, "pill-a", 0.72),
                ProviderDetection(3, "pill-b", 0.99),
            )
        ),
        evidence_store=VisionEvidenceStore(tmp_path / "evidence", generate_annotation=False),
        minimum_confidence=0.80,
    )

    result = adapter.verify_medication(expected_contents=_expected(), base_position=BasePosition.A)

    assert result.decision is VerificationDecision.AMBIGUOUS


def test_extra_known_medication_is_detected_as_mismatch(tmp_path: Path) -> None:
    adapter = ProductionVisionAdapter(
        camera=_Camera(),
        calibration=_catalog(tmp_path),
        provider=_Provider(
            (
                ProviderDetection(1, "pill-a", 0.99),
                ProviderDetection(2, "pill-a", 0.99),
                ProviderDetection(3, "pill-b", 0.99),
                ProviderDetection(4, "pill-b", 0.99),
            )
        ),
        evidence_store=VisionEvidenceStore(tmp_path / "evidence", generate_annotation=False),
    )

    result = adapter.verify_medication(expected_contents=_expected(), base_position=BasePosition.A)

    assert result.decision is VerificationDecision.MISMATCH


def test_unknown_pill_type_and_provider_outage_are_fail_closed(tmp_path: Path) -> None:
    catalog = _catalog(tmp_path)
    unknown = ProductionVisionAdapter(
        camera=_Camera(),
        calibration=catalog,
        provider=_Provider((ProviderDetection(1, "unregistered", 0.99),)),
        evidence_store=VisionEvidenceStore(tmp_path / "unknown", generate_annotation=False),
    )
    unavailable = ProductionVisionAdapter(
        camera=_Camera(),
        calibration=catalog,
        provider=_UnavailableProvider(),
        evidence_store=VisionEvidenceStore(tmp_path / "offline", generate_annotation=False),
    )

    assert (
        unknown.verify_medication(
            expected_contents=_expected(),
            base_position=BasePosition.A,
        ).decision
        is VerificationDecision.UNKNOWN
    )
    result = unavailable.verify_medication(
        expected_contents=_expected(),
        base_position=BasePosition.A,
    )
    assert result.decision is VerificationDecision.UNAVAILABLE
    assert result.evidence_reference is not None
