from __future__ import annotations

import sys
from pathlib import Path
from openai import OpenAI
from src.system_proto_1.features.image_process_GenAI.image_loader import collect_images
from src.system_proto_1.features.image_process_GenAI.models import AppConfig, ProcessingOptions, ProcessingResult
from src.system_proto_1.features.image_process_GenAI.object_detector import identify_objects
from src.system_proto_1.features.image_process_GenAI.output_generator import (
    build_output_paths,
    generate_annotated_image,
    save_analysis_outputs,
    save_batch_summary,
)
# from models import AppConfig, ProcessingOptions, ProcessingResult
#from object_detector import identify_objects
#from output_generator import (
#    build_output_paths,
#    generate_annotated_image,
#    save_analysis_outputs,
#    save_batch_summary,
#)


def process_image(
    client: OpenAI,
    image_path: Path,
    output_dir: Path,
    config: AppConfig,
    options: ProcessingOptions,
) -> ProcessingResult:
    """Run identification and optional annotation for one image."""

    output_paths = build_output_paths(output_dir, image_path.stem)

    outputs_exist = (
        output_paths.analysis_json.exists()
        and output_paths.objects_csv.exists()
        and (
            not options.create_annotated_image
            or output_paths.annotated_image.exists()
        )
    )

    if not options.overwrite and outputs_exist:
        print(f"Skipping existing output: {image_path.name}")
        return {
            "image": image_path.name,
            "status": "skipped",
            "analysis_path": str(output_paths.analysis_json),
            "csv_path": str(output_paths.objects_csv),
            "annotated_path": (
                str(output_paths.annotated_image)
                if output_paths.annotated_image.exists()
                else None
            ),
        }

    print(f"Analyzing {image_path.name}")
    analysis = identify_objects(client, image_path, config)

    save_analysis_outputs(
        analysis=analysis,
        image_name=image_path.name,
        output_paths=output_paths,
    )

    if options.create_annotated_image:
        print(f"Creating annotation {output_paths.annotated_image.name}")
        generate_annotated_image(
            client=client,
            image_path=image_path,
            output_path=output_paths.annotated_image,
            analysis=analysis,
            config=config,
        )

    return {
        "image": image_path.name,
        "status": "completed",
        "object_count": analysis["object_count"],
        "type_count": len(analysis["visual_types"]),
        "analysis_path": str(output_paths.analysis_json),
        "csv_path": str(output_paths.objects_csv),
        "annotated_path": (
            str(output_paths.annotated_image)
            if options.create_annotated_image
            else None
        ),
    }


def run_pipeline(
    input_path: Path,
    output_dir: Path,
    config: AppConfig,
    options: ProcessingOptions,
) -> list[ProcessingResult]:
    """Process one image or every supported image in a directory."""

    images = collect_images(input_path)
    output_dir.mkdir(parents=True, exist_ok=True)

    client = OpenAI()
    results: list[ProcessingResult] = []

    for index, image_path in enumerate(images, start=1):
        print(f"\n[{index}/{len(images)}] {image_path.name}")

        try:
            result = process_image(
                client=client,
                image_path=image_path,
                output_dir=output_dir,
                config=config,
                options=options,
            )
        except Exception as error:
            print(f"Failed: {error}", file=sys.stderr)
            result = {
                "image": image_path.name,
                "status": "failed",
                "error": str(error),
            }

        results.append(result)

    summary_path = output_dir / "batch_summary.csv"
    save_batch_summary(results, summary_path)
    print(f"\nDone. Summary: {summary_path.resolve()}")

    return results