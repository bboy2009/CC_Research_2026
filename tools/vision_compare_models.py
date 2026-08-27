"""Compare multiple OpenAI vision-capable models on one labelled M5 dataset."""

from __future__ import annotations

import argparse
import csv
import json
from dataclasses import asdict
from pathlib import Path

from medicine_dispenser.adapters.camera import FileCameraAdapter
from medicine_dispenser.adapters.vision import (
    CalibrationCatalog,
    ProductionVisionAdapter,
    VisionEvidenceStore,
)
from medicine_dispenser.adapters.vision.openai_provider import OpenAIResponsesVisionProvider
from medicine_dispenser.application.vision_model_comparison import (
    ModelComparisonReport,
    ModelComparisonRow,
    build_model_comparison_row,
    recommend_model,
)
from medicine_dispenser.application.vision_validation import (
    VisionValidationRunner,
    VisionValidationThresholds,
    load_validation_manifest,
)

# Standard API token prices observed from OpenAI model documentation on 2026-08-22.
# They are reference list prices, not an exact per-image cost estimate.
_PRICE_PER_MTOK_USD: dict[str, tuple[float, float]] = {
    "gpt-5-nano": (0.05, 0.40),
    "gpt-5.4-nano": (0.20, 1.25),
    "gpt-5.6-luna": (0.20, 1.20),
    "gpt-5-mini": (0.25, 2.00),
    "gpt-4.1-mini": (0.40, 1.60),
    "gpt-5.6-terra": (2.00, 12.00),
    "gpt-5.6-sol": (5.00, 30.00),
    "gpt-5.6": (5.00, 30.00),
}
_PRICE_AS_OF = "2026-08-22"
_DEFAULT_MODELS = "gpt-5-nano,gpt-5.6-luna,gpt-5-mini,gpt-4.1-mini"


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Run the same labelled medication-image dataset against multiple OpenAI "
            "vision-capable models and write JSON/CSV/Markdown comparison reports."
        )
    )
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--calibration-dir", type=Path, required=True)
    parser.add_argument(
        "--models",
        default=_DEFAULT_MODELS,
        help=(
            "Comma-separated model IDs. Default: gpt-5-nano,gpt-5.6-luna,gpt-5-mini,gpt-4.1-mini"
        ),
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("data/medicine_dispenser/vision/validation/model_comparison"),
    )
    parser.add_argument("--image-detail", choices=("low", "auto", "high"), default="high")
    parser.add_argument("--minimum-confidence", type=float, default=0.80)
    parser.add_argument("--min-exact-match", type=float)
    parser.add_argument("--min-precision", type=float)
    parser.add_argument("--min-recall", type=float)
    parser.add_argument("--min-count-exact", type=float)
    parser.add_argument(
        "--no-annotations",
        action="store_true",
        help="Skip annotated evidence images to reduce disk use and validation time.",
    )
    return parser


def _models(value: str) -> tuple[str, ...]:
    values = tuple(dict.fromkeys(item.strip() for item in value.split(",") if item.strip()))
    if not values:
        raise ValueError("At least one model must be supplied with --models.")
    return values


def _thresholds(args: argparse.Namespace) -> VisionValidationThresholds | None:
    values = (
        args.min_exact_match,
        args.min_precision,
        args.min_recall,
        args.min_count_exact,
    )
    if all(value is None for value in values):
        return None
    if any(value is None for value in values):
        raise ValueError(
            "Either omit all acceptance thresholds or provide all four threshold arguments."
        )
    return VisionValidationThresholds(
        minimum_whole_container_exact_match=float(args.min_exact_match),
        minimum_per_medication_precision=float(args.min_precision),
        minimum_per_medication_recall=float(args.min_recall),
        minimum_per_medication_count_exact_rate=float(args.min_count_exact),
    )


def _write_csv(path: Path, rows: tuple[ModelComparisonRow, ...]) -> None:
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(asdict(rows[0]).keys()))
        writer.writeheader()
        for row in rows:
            writer.writerow(asdict(row))


def _fmt(value: float | None, digits: int = 3) -> str:
    return "n/a" if value is None else f"{value:.{digits}f}"


def _write_markdown(path: Path, comparison: ModelComparisonReport) -> None:
    lines = [
        "# M5 Vision Model Comparison",
        "",
        f"Pricing reference date: {comparison.price_reference_date}",
        "",
        (
            "Pricing columns are standard per-million-token list prices used only as a "
            "relative reference. Actual image-analysis cost depends on image/detail token usage."
        ),
        "",
        "| Model | Exact | Precision | Recall | Count exact | Avg ms | P95 ms | Input $/MTok | "
        "Output $/MTok | Gate |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for row in comparison.rows:
        gate = (
            "not evaluated"
            if row.passes_thresholds is None
            else ("PASS" if row.passes_thresholds else "FAIL")
        )
        lines.append(
            f"| {row.model} | {row.exact_match_rate:.3f} | {row.macro_precision:.3f} | "
            f"{row.macro_recall:.3f} | {row.macro_count_exact_rate:.3f} | "
            f"{_fmt(row.average_latency_ms, 1)} | {_fmt(row.p95_latency_ms, 1)} | "
            f"{_fmt(row.input_price_per_mtok_usd, 2)} | "
            f"{_fmt(row.output_price_per_mtok_usd, 2)} | {gate} |"
        )
    lines.extend(
        [
            "",
            f"**Recommended model:** {comparison.recommended_model or 'none'}",
            "",
            comparison.recommendation_basis,
            "",
        ]
    )
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    args = _parser().parse_args()
    models = _models(args.models)
    thresholds = _thresholds(args)
    cases = load_validation_manifest(args.manifest)
    catalog = CalibrationCatalog.load(args.calibration_dir)
    args.output_dir.mkdir(parents=True, exist_ok=True)

    rows: list[ModelComparisonRow] = []
    for model in models:
        safe_name = model.replace("/", "_").replace(":", "_")
        print(f"\n=== {model} ===")
        model_dir = args.output_dir / safe_name
        evidence_dir = model_dir / "evidence"
        report_file = model_dir / "validation_report.json"
        provider = OpenAIResponsesVisionProvider(
            model=model,
            image_detail=args.image_detail,
        )
        adapter = ProductionVisionAdapter(
            camera=FileCameraAdapter({}),
            calibration=catalog,
            provider=provider,
            evidence_store=VisionEvidenceStore(
                evidence_dir,
                generate_annotation=not args.no_annotations,
            ),
            minimum_confidence=args.minimum_confidence,
        )
        report = VisionValidationRunner(adapter).run(cases, thresholds=thresholds)
        report_file.parent.mkdir(parents=True, exist_ok=True)
        report_file.write_text(json.dumps(asdict(report), indent=2), encoding="utf-8")
        pricing = _PRICE_PER_MTOK_USD.get(model)
        row = build_model_comparison_row(
            model=model,
            report=report,
            report_file=report_file,
            input_price_per_mtok_usd=None if pricing is None else pricing[0],
            output_price_per_mtok_usd=None if pricing is None else pricing[1],
        )
        rows.append(row)
        print(
            f"exact={row.exact_match_rate:.3f} precision={row.macro_precision:.3f} "
            f"recall={row.macro_recall:.3f} count_exact={row.macro_count_exact_rate:.3f} "
            f"avg_ms={_fmt(row.average_latency_ms, 1)}"
        )

    row_tuple = tuple(rows)
    recommended, basis = recommend_model(row_tuple)
    comparison = ModelComparisonReport(
        price_reference_date=_PRICE_AS_OF,
        models_requested=models,
        recommended_model=recommended,
        recommendation_basis=basis,
        rows=row_tuple,
    )
    (args.output_dir / "model_comparison.json").write_text(
        json.dumps(asdict(comparison), indent=2),
        encoding="utf-8",
    )
    _write_csv(args.output_dir / "model_comparison.csv", row_tuple)
    _write_markdown(args.output_dir / "model_comparison.md", comparison)

    print("\n=== comparison ===")
    for row in row_tuple:
        gate = (
            "NOT EVALUATED"
            if row.passes_thresholds is None
            else ("PASS" if row.passes_thresholds else "FAIL")
        )
        print(
            f"{row.model}: exact={row.exact_match_rate:.3f}, "
            f"avg={_fmt(row.average_latency_ms, 1)} ms, "
            f"input=${_fmt(row.input_price_per_mtok_usd, 2)}/MTok, gate={gate}"
        )
    print(f"Recommended: {recommended or 'none'}")
    print(basis)
    print(f"Reports: {args.output_dir.resolve()}")

    if thresholds is not None and recommended is None:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
