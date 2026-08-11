from __future__ import annotations

import base64
import csv
import json
from pathlib import Path
from typing import Any
from openai import OpenAI
from src.system_proto_1.features.image_process_GenAI.models import AnalysisResult, AppConfig, OutputPaths, ProcessingResult
from src.system_proto_1.features.image_process_GenAI.object_detector import call_with_retries


ANNOTATION_PROMPT_TEMPLATE = """
Edit the supplied image while preserving the original photograph as closely
as possible.

The image contains {object_count} medicine objects grouped as follows:
{type_summary}

Create an object-detection annotation image.

Requirements:
1. Preserve the original canvas orientation, composition, background, ruler,
   shadows, reflections, pill positions, pill colors, pill shapes, and crop.
2. Do not add, remove, rotate, resize, relocate, or redesign any object.
3. Draw one smooth, thin outline around the visible outer edge of every pill.
4. Keep touching pills as separate outlined objects where boundaries permit.
5. Use the same outline color for objects in the same visual type:
   A=red, B=yellow, C=green, D=blue, E=magenta, F=cyan.
6. Add a small label near each object: "Object <number> — Type <letter>".
7. Do not place labels over pills.
8. Do not outline rulers, shadows, reflections, or background items.
9. Do not add a legend, table, decorative elements, or new objects.
10. Return only the edited image.
""".strip()


def build_output_paths(output_dir: Path, image_stem: str) -> OutputPaths:
    """Build all output paths for one source image."""

    return OutputPaths(
        analysis_json=output_dir / f"{image_stem}_analysis.json",
        objects_csv=output_dir / f"{image_stem}_objects.csv",
        annotated_image=output_dir / f"{image_stem}_annotated.jpg",
    )


def build_type_summary(analysis: AnalysisResult) -> str:
    """Convert visual group data into concise image-editing instructions."""

    lines: list[str] = []

    for item in analysis["visual_types"]:
        object_ids = ", ".join(str(value) for value in item["object_ids"])
        lines.append(
            f"- Type {item['visual_type_id']}: "
            f"{item['visual_type_name']}; objects: {object_ids}"
        )

    return "\n".join(lines)


def generate_annotated_image(
    client: OpenAI,
    image_path: Path,
    output_path: Path,
    analysis: AnalysisResult,
    config: AppConfig,
) -> None:
    """Use the image-editing model to draw outlines and labels."""

    prompt = ANNOTATION_PROMPT_TEMPLATE.format(
        object_count=analysis["object_count"],
        type_summary=build_type_summary(analysis),
    )

    def request() -> Any:
        with image_path.open("rb") as image_file:
            return client.images.edit(
                model=config.image_model,
                image=image_file,
                prompt=prompt,
                quality=config.image_quality,
                size=config.image_size,
                output_format=config.output_format,
                output_compression=config.output_compression,
            )

    response = call_with_retries(request, config)

    if not response.data or not response.data[0].b64_json:
        raise RuntimeError("Image editing returned no image data.")

    output_path.write_bytes(
        base64.b64decode(response.data[0].b64_json)
    )


def save_analysis_json(
    analysis: AnalysisResult,
    output_path: Path,
) -> None:
    """Save the complete structured analysis as JSON."""

    output_path.write_text(
        json.dumps(analysis, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def save_objects_csv(
    analysis: AnalysisResult,
    image_name: str,
    output_path: Path,
) -> None:
    """Save one CSV row per identified pill object."""

    fields = [
        "image_filename",
        "object_id",
        "visual_type_id",
        "visual_type_name",
        "dosage_form",
        "dominant_color",
        "shape",
        "transparent",
        "touching_other_objects",
        "touching_object_ids",
        "visible_imprint",
        "confidence",
    ]

    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()

        for object_data in analysis["objects"]:
            writer.writerow(
                {
                    "image_filename": image_name,
                    "object_id": object_data.get("object_id"),
                    "visual_type_id": object_data.get("visual_type_id"),
                    "visual_type_name": object_data.get("visual_type_name"),
                    "dosage_form": object_data.get("dosage_form"),
                    "dominant_color": object_data.get("dominant_color"),
                    "shape": object_data.get("shape"),
                    "transparent": object_data.get("transparent"),
                    "touching_other_objects": object_data.get(
                        "touching_other_objects"
                    ),
                    "touching_object_ids": "|".join(
                        str(value)
                        for value in object_data.get(
                            "touching_object_ids", []
                        )
                    ),
                    "visible_imprint": object_data.get("visible_imprint"),
                    "confidence": object_data.get("confidence"),
                }
            )


def save_analysis_outputs(
    analysis: AnalysisResult,
    image_name: str,
    output_paths: OutputPaths,
) -> None:
    """Save JSON and CSV outputs for one image."""

    save_analysis_json(analysis, output_paths.analysis_json)
    save_objects_csv(analysis, image_name, output_paths.objects_csv)


def save_batch_summary(
    results: list[ProcessingResult],
    path: Path,
) -> None:
    """Save one processing-status row per input image."""

    fields = [
        "image",
        "status",
        "object_count",
        "type_count",
        "analysis_path",
        "csv_path",
        "annotated_path",
        "error",
    ]

    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()

        for result in results:
            writer.writerow(
                {field: result.get(field) for field in fields}
            )