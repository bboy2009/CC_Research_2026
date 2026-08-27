"""Empirical M5 vision-validation metrics over labelled container images."""

from __future__ import annotations

import csv
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path

from medicine_dispenser.domain.enums import BasePosition
from medicine_dispenser.domain.models import ContainerMedication
from medicine_dispenser.ports.vision_port import VerificationDecision, VisionPort


@dataclass(frozen=True, slots=True)
class VisionValidationCase:
    image_path: Path
    expected_counts: dict[int, int]


@dataclass(frozen=True, slots=True)
class MedicationMetric:
    medication_id: int
    true_positive_count: int
    false_positive_count: int
    false_negative_count: int
    precision: float
    recall: float
    count_exact_rate: float


@dataclass(frozen=True, slots=True)
class VisionValidationThresholds:
    minimum_whole_container_exact_match: float
    minimum_per_medication_precision: float
    minimum_per_medication_recall: float
    minimum_per_medication_count_exact_rate: float

    def __post_init__(self) -> None:
        for value in asdict(self).values():
            if not 0.0 <= float(value) <= 1.0:
                raise ValueError("Vision validation thresholds must be between 0.0 and 1.0.")


@dataclass(frozen=True, slots=True)
class ValidationCaseResult:
    image_path: str
    decision: str
    expected_counts: dict[int, int]
    detected_counts: dict[int, int]
    evidence_reference: str | None
    message: str | None
    processing_time_ms: int | None


@dataclass(frozen=True, slots=True)
class VisionValidationReport:
    total_cases: int
    match_cases: int
    mismatch_cases: int
    ambiguous_cases: int
    unknown_cases: int
    unavailable_cases: int
    whole_container_exact_match_rate: float
    medication_metrics: tuple[MedicationMetric, ...]
    thresholds: VisionValidationThresholds | None
    passes_thresholds: bool | None
    cases: tuple[ValidationCaseResult, ...]


class VisionValidationRunner:
    """Run labelled images through the actual VisionPort and calculate acceptance metrics."""

    def __init__(self, vision: VisionPort) -> None:
        self._vision = vision

    def run(
        self,
        cases: tuple[VisionValidationCase, ...],
        *,
        thresholds: VisionValidationThresholds | None = None,
    ) -> VisionValidationReport:
        if not cases:
            raise ValueError("At least one validation case is required.")

        results: list[ValidationCaseResult] = []
        decisions: Counter[VerificationDecision] = Counter()
        medication_ids: set[int] = set()
        case_pairs: list[tuple[dict[int, int], dict[int, int]]] = []
        exact_cases = 0

        for case in cases:
            medication_ids.update(case.expected_counts)
            expected = tuple(
                ContainerMedication(
                    container_id="C-999999",
                    medication_id=medication_id,
                    quantity=quantity,
                )
                for medication_id, quantity in sorted(case.expected_counts.items())
            )
            verification = self._vision.verify_medication(
                expected_contents=expected,
                base_position=BasePosition.A,
                image_reference=str(case.image_path),
            )
            decisions[verification.decision] += 1
            detected_counter = Counter(
                item.medication_id for item in verification.detected_medications
            )
            detected_counts = dict(sorted(detected_counter.items()))
            medication_ids.update(detected_counts)
            case_pairs.append((case.expected_counts, detected_counts))
            if (
                verification.decision is VerificationDecision.MATCH
                and detected_counts == case.expected_counts
            ):
                exact_cases += 1
            results.append(
                ValidationCaseResult(
                    image_path=str(case.image_path),
                    decision=verification.decision.value,
                    expected_counts=dict(sorted(case.expected_counts.items())),
                    detected_counts=detected_counts,
                    evidence_reference=verification.evidence_reference,
                    message=verification.message,
                    processing_time_ms=verification.processing_time_ms,
                )
            )

        metrics = tuple(
            _medication_metric(medication_id, case_pairs)
            for medication_id in sorted(medication_ids)
        )
        exact_rate = exact_cases / len(cases)
        passes = None if thresholds is None else _passes(exact_rate, metrics, thresholds)
        return VisionValidationReport(
            total_cases=len(cases),
            match_cases=decisions[VerificationDecision.MATCH],
            mismatch_cases=decisions[VerificationDecision.MISMATCH],
            ambiguous_cases=decisions[VerificationDecision.AMBIGUOUS],
            unknown_cases=decisions[VerificationDecision.UNKNOWN],
            unavailable_cases=decisions[VerificationDecision.UNAVAILABLE],
            whole_container_exact_match_rate=exact_rate,
            medication_metrics=metrics,
            thresholds=thresholds,
            passes_thresholds=passes,
            cases=tuple(results),
        )


def load_validation_manifest(path: Path) -> tuple[VisionValidationCase, ...]:
    """Load CSV rows: image,medication_id,quantity; repeated image rows form a multiset."""

    if not path.is_file():
        raise FileNotFoundError(path)
    grouped: dict[str, dict[int, int]] = defaultdict(dict)
    with path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        required = {"image", "medication_id", "quantity"}
        if reader.fieldnames is None or not required.issubset(reader.fieldnames):
            raise ValueError(
                "Validation CSV must contain image, medication_id, and quantity columns."
            )
        for row_number, row in enumerate(reader, start=2):
            image = (row.get("image") or "").strip()
            if not image:
                raise ValueError(f"Row {row_number}: image is required.")
            try:
                medication_id = int((row.get("medication_id") or "").strip())
                quantity = int((row.get("quantity") or "").strip())
            except ValueError as error:
                raise ValueError(
                    f"Row {row_number}: medication_id and quantity must be integers."
                ) from error
            if medication_id <= 0 or quantity <= 0:
                raise ValueError(f"Row {row_number}: medication_id and quantity must be positive.")
            if medication_id in grouped[image]:
                raise ValueError(
                    f"Row {row_number}: duplicate medication_id {medication_id} for image {image}."
                )
            grouped[image][medication_id] = quantity

    base = path.parent
    return tuple(
        VisionValidationCase(
            image_path=(base / image).resolve(),
            expected_counts=dict(sorted(counts.items())),
        )
        for image, counts in sorted(grouped.items())
    )


def _medication_metric(
    medication_id: int,
    cases: list[tuple[dict[int, int], dict[int, int]]],
) -> MedicationMetric:
    tp = fp = fn = exact = 0
    relevant_cases = 0
    for expected, detected in cases:
        expected_count = expected.get(medication_id, 0)
        detected_count = detected.get(medication_id, 0)
        if expected_count or detected_count:
            relevant_cases += 1
            if expected_count == detected_count:
                exact += 1
        tp += min(expected_count, detected_count)
        fp += max(0, detected_count - expected_count)
        fn += max(0, expected_count - detected_count)
    precision = 1.0 if tp + fp == 0 else tp / (tp + fp)
    recall = 1.0 if tp + fn == 0 else tp / (tp + fn)
    count_exact_rate = 1.0 if relevant_cases == 0 else exact / relevant_cases
    return MedicationMetric(
        medication_id=medication_id,
        true_positive_count=tp,
        false_positive_count=fp,
        false_negative_count=fn,
        precision=precision,
        recall=recall,
        count_exact_rate=count_exact_rate,
    )


def _passes(
    exact_rate: float,
    metrics: tuple[MedicationMetric, ...],
    thresholds: VisionValidationThresholds,
) -> bool:
    if exact_rate < thresholds.minimum_whole_container_exact_match:
        return False
    return all(
        metric.precision >= thresholds.minimum_per_medication_precision
        and metric.recall >= thresholds.minimum_per_medication_recall
        and metric.count_exact_rate >= thresholds.minimum_per_medication_count_exact_rate
        for metric in metrics
    )
