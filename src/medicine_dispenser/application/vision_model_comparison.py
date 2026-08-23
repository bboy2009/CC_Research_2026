"""Pure comparison/ranking logic for M5 empirical vision model evaluation."""

from __future__ import annotations

import statistics
from dataclasses import dataclass
from pathlib import Path

from medicine_dispenser.application.vision_validation import VisionValidationReport


@dataclass(frozen=True, slots=True)
class ModelComparisonRow:
    model: str
    total_cases: int
    exact_match_rate: float
    macro_precision: float
    macro_recall: float
    macro_count_exact_rate: float
    ambiguous_cases: int
    unknown_cases: int
    unavailable_cases: int
    average_latency_ms: float | None
    p95_latency_ms: float | None
    input_price_per_mtok_usd: float | None
    output_price_per_mtok_usd: float | None
    passes_thresholds: bool | None
    report_file: str


@dataclass(frozen=True, slots=True)
class ModelComparisonReport:
    price_reference_date: str
    models_requested: tuple[str, ...]
    recommended_model: str | None
    recommendation_basis: str
    rows: tuple[ModelComparisonRow, ...]


def build_model_comparison_row(
    *,
    model: str,
    report: VisionValidationReport,
    report_file: Path,
    input_price_per_mtok_usd: float | None,
    output_price_per_mtok_usd: float | None,
) -> ModelComparisonRow:
    precision = [metric.precision for metric in report.medication_metrics]
    recall = [metric.recall for metric in report.medication_metrics]
    count_exact = [metric.count_exact_rate for metric in report.medication_metrics]
    latencies = [
        case.processing_time_ms for case in report.cases if case.processing_time_ms is not None
    ]
    return ModelComparisonRow(
        model=model,
        total_cases=report.total_cases,
        exact_match_rate=report.whole_compartment_exact_match_rate,
        macro_precision=_mean(precision),
        macro_recall=_mean(recall),
        macro_count_exact_rate=_mean(count_exact),
        ambiguous_cases=report.ambiguous_cases,
        unknown_cases=report.unknown_cases,
        unavailable_cases=report.unavailable_cases,
        average_latency_ms=(statistics.fmean(latencies) if latencies else None),
        p95_latency_ms=_percentile_95(latencies),
        input_price_per_mtok_usd=input_price_per_mtok_usd,
        output_price_per_mtok_usd=output_price_per_mtok_usd,
        passes_thresholds=report.passes_thresholds,
        report_file=str(report_file),
    )


def recommend_model(rows: tuple[ModelComparisonRow, ...]) -> tuple[str | None, str]:
    if not rows:
        return None, "No model results were supplied."

    passing = [row for row in rows if row.passes_thresholds is True]
    if passing:
        priced = [row for row in passing if row.input_price_per_mtok_usd is not None]
        candidates = priced or passing
        best = min(
            candidates,
            key=lambda row: (
                float("inf")
                if row.input_price_per_mtok_usd is None
                else row.input_price_per_mtok_usd,
                -row.exact_match_rate,
                row.average_latency_ms if row.average_latency_ms is not None else float("inf"),
            ),
        )
        return (
            best.model,
            "Lowest listed input-token price among models that passed all supplied thresholds.",
        )

    if any(row.passes_thresholds is False for row in rows):
        return (
            None,
            "No tested model passed all supplied acceptance thresholds; no model is recommended.",
        )

    best = max(
        rows,
        key=lambda row: (
            row.exact_match_rate,
            (row.macro_precision + row.macro_recall) / 2,
            row.macro_count_exact_rate,
            -(
                row.input_price_per_mtok_usd
                if row.input_price_per_mtok_usd is not None
                else float("inf")
            ),
        ),
    )
    return (
        best.model,
        (
            "Exploratory ranking: highest observed exact-match/accuracy metrics; "
            "thresholds were not supplied."
        ),
    )


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 1.0


def _percentile_95(values: list[int]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    rank = max(0, min(len(ordered) - 1, int(round(0.95 * (len(ordered) - 1)))))
    return float(ordered[rank])
