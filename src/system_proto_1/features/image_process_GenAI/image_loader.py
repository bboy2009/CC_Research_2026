from __future__ import annotations
import base64
import mimetypes
from pathlib import Path
from src.system_proto_1.features.image_process_GenAI.models import SUPPORTED_IMAGE_EXTENSIONS


def collect_images(input_path: Path) -> list[Path]:
    """Return supported image files from one file or a directory."""

    if input_path.is_file():
        if input_path.suffix.lower() not in SUPPORTED_IMAGE_EXTENSIONS:
            raise ValueError(
                f"Unsupported image extension: {input_path.suffix}"
            )
        return [input_path]

    if not input_path.is_dir():
        raise FileNotFoundError(
            f"Input path not found: {input_path.resolve()}"
        )

    images = sorted(
        path
        for path in input_path.iterdir()
        if (
            path.is_file()
            and path.suffix.lower() in SUPPORTED_IMAGE_EXTENSIONS
        )
    )

    if not images:
        raise ValueError(
            f"No supported images found in {input_path.resolve()}"
        )

    return images



def encode_image_as_data_url(image_path: Path) -> str:
    """Read an image and encode it as a base64 data URL."""

    if not image_path.is_file():
        raise FileNotFoundError(
            f"Image file not found: {image_path.resolve()}"
        )

    mime_type, _ = mimetypes.guess_type(image_path.name)
    mime_type = mime_type or "image/jpeg"

    encoded = base64.b64encode(image_path.read_bytes()).decode("utf-8")
    return f"data:{mime_type};base64,{encoded}"