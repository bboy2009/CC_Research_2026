"""Repeatable accuracy experiment runner for the vision prototype."""

from __future__ import annotations
import argparse
import csv
import json
from collections import Counter
from pathlib import Path
from statistics import mean
from src.system_proto_3.database.calibration_repository import CalibrationRepository
from src.system_proto_3.database.database import Database
from src.system_proto_3.database.pill_repository import PillRepository
from src.system_proto_3.experiments.metrics import AggregateMetrics, compare_counts, per_type_metrics
from src.system_proto_3.models.vision_configuration import VisionConfiguration
from src.system_proto_3.vision.calibration_manager import CalibrationManager
from src.system_proto_3.vision.vision_service import VisionService


def load_ground_truth(path: Path) -> dict[str, Counter[str]]:
    """CSV columns: image_filename,pill_type,expected_count."""
    result: dict[str, Counter[str]] = {}
    with path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        required = {"image_filename", "pill_type", "expected_count"}
        if reader.fieldnames is None or not required.issubset(reader.fieldnames):
            raise ValueError(f"Ground truth must contain columns: {sorted(required)}")
        for row in reader:
            filename = row["image_filename"].strip()
            pill_type = row["pill_type"].strip()
            count = int(row["expected_count"])
            if not filename or not pill_type or count < 0:
                raise ValueError(f"Invalid ground-truth row: {row}")
            result.setdefault(filename, Counter())[pill_type] += count
    return result


def run_experiment(
    *,
    calibration_directory: Path,
    image_directory: Path,
    ground_truth_file: Path,
    output_directory: Path,
    database_file: Path,
    repetitions: int = 1,
) -> dict:
    if repetitions <= 0:
        raise ValueError("repetitions must be greater than zero.")
    expected = load_ground_truth(ground_truth_file)
    output_directory.mkdir(parents=True, exist_ok=True)

    prediction_rows: list[dict] = []
    summaries: list[dict] = []
    per_type_runs: list[dict] = []

    with Database(database_file) as database:
        calibration = CalibrationManager(
            pill_repository=PillRepository(database=database),
            calibration_repository=CalibrationRepository(database=database),
        ).import_calibration(calibration_directory)
        service = VisionService()

        for run_number in range(1, repetitions + 1):
            run_output = output_directory / f"run_{run_number:02d}"
            results = service.process_directory(
                image_directory=image_directory,
                calibration_set=calibration,
                configuration=VisionConfiguration(
                    json_directory=run_output / "json",
                    annotation_directory=run_output / "annotations",
                    save_raw_json=True,
                    generate_annotation=True,
                    overwrite_existing=True,
                ),
            )

            predicted: dict[str, Counter[str]] = {}
            processing_times: list[int] = []
            confidences: list[float] = []
            for result in results:
                filename = result.measurement_session.image_filename
                counts = Counter(p.pill_type for p in result.measurement_session.detected_pills)
                predicted[filename] = counts
                processing_times.append(result.processing_time_ms)
                for pill in result.measurement_session.detected_pills:
                    confidences.append(pill.confidence)
                    prediction_rows.append({
                        "run": run_number,
                        "image_filename": filename,
                        "object_number": pill.object_number,
                        "pill_type": pill.pill_type,
                        "confidence": pill.confidence,
                    })

            all_images = sorted(expected.keys() | predicted.keys())
            tp = fp = fn = exact = 0
            for filename in all_images:
                e = expected.get(filename, Counter())
                p = predicted.get(filename, Counter())
                a, b, c = compare_counts(e, p)
                tp += a; fp += b; fn += c
                exact += int(e == p)

            aggregate = AggregateMetrics(
                images=len(all_images),
                exact_image_matches=exact,
                expected_pills=sum(sum(c.values()) for c in expected.values()),
                predicted_pills=sum(sum(c.values()) for c in predicted.values()),
                true_positive=tp,
                false_positive=fp,
                false_negative=fn,
            )
            summaries.append({
                "run": run_number,
                "images": aggregate.images,
                "exact_image_accuracy": aggregate.exact_image_accuracy,
                "expected_pills": aggregate.expected_pills,
                "predicted_pills": aggregate.predicted_pills,
                "precision": aggregate.precision,
                "recall": aggregate.recall,
                "f1": aggregate.f1,
                "average_confidence": mean(confidences) if confidences else 0.0,
                "average_processing_time_ms": mean(processing_times) if processing_times else 0.0,
            })
            for row in per_type_metrics(expected, predicted):
                per_type_runs.append({"run": run_number, **row})

    _write_csv(output_directory / "predictions.csv", prediction_rows)
    _write_csv(output_directory / "per_type_metrics.csv", per_type_runs)
    _write_csv(output_directory / "run_summary.csv", summaries)

    report = {
        "repetitions": repetitions,
        "runs": summaries,
        "mean_exact_image_accuracy": mean(r["exact_image_accuracy"] for r in summaries),
        "mean_precision": mean(r["precision"] for r in summaries),
        "mean_recall": mean(r["recall"] for r in summaries),
        "mean_f1": mean(r["f1"] for r in summaries),
    }
    (output_directory / "summary.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def _write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run pill-identification accuracy experiments.")
    parser.add_argument("--calibration-dir", type=Path, required=True)
    parser.add_argument("--image-dir", type=Path, required=True)
    parser.add_argument("--ground-truth", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--database", type=Path, default=Path("data/system_proto_2/database/vision.db"))
    parser.add_argument("--repetitions", type=int, default=1)
    args = parser.parse_args()
    report = run_experiment(
        calibration_directory=args.calibration_dir,
        image_directory=args.image_dir,
        ground_truth_file=args.ground_truth,
        output_directory=args.output_dir,
        database_file=args.database,
        repetitions=args.repetitions,
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
