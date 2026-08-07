from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

from src.system_proto_1.features.image_process_GenAI.flow_orchestrator import run_pipeline
from src.system_proto_1.features.image_process_GenAI.models import AppConfig, ProcessingOptions


# -----------------------------------------------------------------------------
# USER CONFIGURATION
# -----------------------------------------------------------------------------

# This can point to one image or to a directory containing multiple images.
INPUT_PATH = Path("data/samples/SampleSet01/Pill_C_6.jpg")

# All generated JSON, CSV, and annotated JPG files are written here.
OUTPUT_DIRECTORY = Path("data/system_proto_1/output/pill_annotations")

# OpenAI model and request configuration.
APP_CONFIG = AppConfig(
    vision_model="gpt-5.6",
    image_model="gpt-image-2",
    image_quality="high",
    image_size="auto",
    output_format="jpeg",
    output_compression=95,
    max_retries=3,
    retry_delay_seconds=3.0,
)

# Pipeline behavior.
PROCESSING_OPTIONS = ProcessingOptions(
    create_annotated_image=True,
    overwrite=False,
)


# -----------------------------------------------------------------------------
# APPLICATION ENTRY POINT
# -----------------------------------------------------------------------------


def main() -> None:
    """Load environment settings and execute the pill-analysis pipeline."""

    load_dotenv()

    if not os.getenv("OPENAI_API_KEY"):
        raise EnvironmentError(
            "OPENAI_API_KEY is missing. Add it to the environment or .env file."
        )

    run_pipeline(
        input_path=INPUT_PATH,
        output_dir=OUTPUT_DIRECTORY,
        config=APP_CONFIG,
        options=PROCESSING_OPTIONS,
    )


if __name__ == "__main__":
    main()