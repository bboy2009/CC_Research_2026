"""Run the M5 labelled-image validation set against production medication vision."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from medicine_dispenser.adapters.camera import FileCameraAdapter
from medicine_dispenser.adapters.vision import (
    CalibrationCatalog,
    CascadingVisionProvider,
    ProductionVisionAdapter,
    VisionEvidenceStore,
)
from medicine_dispenser.adapters.vision.openai_provider import OpenAIResponsesVisionProvider
from medicine_dispenser.application.vision_validation import (
    VisionValidationRunner,
    VisionValidationThresholds,
    load_validation_manifest,
)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate production medication vision against a labelled CSV dataset."
    )
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--calibration-dir", type=Path, required=True)
    parser.add_argument(
        "--evidence-dir",
        type=Path,
        default=Path("data/medicine_dispenser/vision/evidence/validation"),
    )
    parser.add_argument("--output", type=Path, default=Path("vision_validation_report.json"))
    parser.add_argument("--primary-model", default="gpt-5.6-luna")
    parser.add_argument("--fallback-model", default="gpt-5.6")
    parser.add_argument(
        "--fallback-confidence-threshold",
        type=float,
        default=0.85,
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
        help="Skip annotated evidence images.",
    )
    return parser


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


def main() -> int:
    args = _parser().parse_args()
    thresholds = _thresholds(args)
    catalog = CalibrationCatalog.load(args.calibration_dir)
    primary_provider = OpenAIResponsesVisionProvider(
        model=args.primary_model,
        image_detail=args.image_detail,
    )
    fallback_provider = OpenAIResponsesVisionProvider(
        model=args.fallback_model,
        image_detail=args.image_detail,
    )
    provider = CascadingVisionProvider(
        primary=primary_provider,
        fallback=fallback_provider,
        fallback_confidence_threshold=args.fallback_confidence_threshold,
    )
    adapter = ProductionVisionAdapter(
        camera=FileCameraAdapter({}),
        calibration=catalog,
        provider=provider,
        evidence_store=VisionEvidenceStore(
            args.evidence_dir,
            generate_annotation=not args.no_annotations,
        ),
        minimum_confidence=args.minimum_confidence,
    )
    report = VisionValidationRunner(adapter).run(
        load_validation_manifest(args.manifest),
        thresholds=thresholds,
    )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(asdict(report), indent=2), encoding="utf-8")

    print(
        "Vision cascade: "
        f"{args.primary_model} -> {args.fallback_model} "
        f"on mismatch or below confidence {args.fallback_confidence_threshold:.2f}"
    )
    print(f"Cases: {report.total_cases}")
    print(f"Whole-container exact match: {report.whole_container_exact_match_rate:.3f}")
    for metric in report.medication_metrics:
        print(
            f"Medication {metric.medication_id}: precision={metric.precision:.3f} "
            f"recall={metric.recall:.3f} count_exact={metric.count_exact_rate:.3f}"
        )
    if report.passes_thresholds is None:
        print("Acceptance gate: NOT EVALUATED (no thresholds supplied)")
        return 0
    if report.passes_thresholds:
        print("Acceptance gate: PASS")
        return 0
    print("Acceptance gate: FAIL")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
