from pathlib import Path

from medicine_dispenser.application.vision_model_comparison import (
    ModelComparisonRow,
    build_model_comparison_row,
    recommend_model,
)
from medicine_dispenser.application.vision_validation import (
    ValidationCaseResult,
    VisionValidationReport,
)


def _report(*, exact: float, passes: bool | None, latency: int) -> VisionValidationReport:
    return VisionValidationReport(
        total_cases=1,
        match_cases=1 if exact == 1.0 else 0,
        mismatch_cases=0 if exact == 1.0 else 1,
        ambiguous_cases=0,
        unknown_cases=0,
        unavailable_cases=0,
        whole_compartment_exact_match_rate=exact,
        medication_metrics=(),
        thresholds=None,
        passes_thresholds=passes,
        cases=(
            ValidationCaseResult(
                image_path="case.jpg",
                decision="MATCH" if exact == 1.0 else "MISMATCH",
                expected_counts={101: 1},
                detected_counts={101: 1} if exact == 1.0 else {},
                evidence_reference=None,
                message=None,
                processing_time_ms=latency,
            ),
        ),
    )


def _row(
    model: str,
    report: VisionValidationReport,
    report_file: Path,
) -> ModelComparisonRow:
    prices = {
        "gpt-5-nano": (0.05, 0.40),
        "gpt-5.6-terra": (2.00, 12.00),
        "gpt-5.6-luna": (0.20, 1.20),
    }
    input_price, output_price = prices[model]
    return build_model_comparison_row(
        model=model,
        report=report,
        report_file=report_file,
        input_price_per_mtok_usd=input_price,
        output_price_per_mtok_usd=output_price,
    )


def test_recommendation_selects_cheapest_model_that_passes_thresholds(tmp_path: Path) -> None:
    cheap = _row("gpt-5-nano", _report(exact=1.0, passes=True, latency=100), tmp_path / "a")
    costly = _row(
        "gpt-5.6-terra",
        _report(exact=1.0, passes=True, latency=50),
        tmp_path / "b",
    )

    recommended, _ = recommend_model((costly, cheap))

    assert recommended == "gpt-5-nano"


def test_recommendation_returns_none_when_all_threshold_runs_fail(tmp_path: Path) -> None:
    row = _row(
        "gpt-5.6-luna",
        _report(exact=0.5, passes=False, latency=100),
        tmp_path / "a",
    )

    recommended, _ = recommend_model((row,))

    assert recommended is None
