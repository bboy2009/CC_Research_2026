from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal


SUPPORTED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
SUPPORTED_IMAGE_QUALITY = Literal["standard", "low", "medium", "high", "auto"]
SUPPORTED_IMAGE_FORMAT = Literal["jpeg", "png", "webp"]


@dataclass(frozen=True)
class AppConfig:
    """Runtime configuration for OpenAI analysis and image annotation."""

    vision_model: str = "gpt-5.6"
    image_model: str = "gpt-image-2"
    image_quality: SUPPORTED_IMAGE_QUALITY = "high"
    image_size: str = "auto"
    output_format: SUPPORTED_IMAGE_FORMAT = "jpeg"
    output_compression: int = 95
    max_retries: int = 3
    retry_delay_seconds: float = 3.0



@dataclass(frozen=True)
class OutputPaths:
    """All files generated for one source image."""

    analysis_json: Path
    objects_csv: Path
    annotated_image: Path



@dataclass(frozen=True)
class ProcessingOptions:
    """Options controlling one execution of the processing pipeline."""

    create_annotated_image: bool = True
    overwrite: bool = False



AnalysisResult = dict[str, Any]
ProcessingResult = dict[str, Any]