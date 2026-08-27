"""File-backed camera adapter for repeatable M5 integration and bench testing."""

from pathlib import Path

from medicine_dispenser.domain.enums import BasePosition
from medicine_dispenser.ports.camera_port import CameraCaptureError, CapturedImage

_MIME_BY_EXTENSION = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}


class FileCameraAdapter:
    """Read configured still images as if they were Base Position cameras."""

    def __init__(self, base_position_images: dict[BasePosition, Path]) -> None:
        self._base_position_images = dict(base_position_images)

    def capture(self, base_position: BasePosition) -> CapturedImage:
        path = self._base_position_images.get(base_position)
        if path is None:
            raise CameraCaptureError(
                f"No file-camera image is configured for Base Position {base_position.value}."
            )
        if not path.is_file():
            raise CameraCaptureError(f"Configured camera image does not exist: {path}")
        extension = path.suffix.lower()
        mime_type = _MIME_BY_EXTENSION.get(extension)
        if mime_type is None:
            raise CameraCaptureError(
                f"Unsupported file-camera format {extension!r}; use JPG, PNG, or WEBP."
            )
        image_bytes = path.read_bytes()
        if not image_bytes:
            raise CameraCaptureError(f"Configured camera image is empty: {path}")
        return CapturedImage(
            filename=path.name,
            extension=extension,
            mime_type=mime_type,
            image_bytes=image_bytes,
            base_position=base_position,
        )
