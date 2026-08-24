"""File-backed camera adapter for repeatable M5 integration and bench testing."""

from pathlib import Path

from medicine_dispenser.domain.enums import Station
from medicine_dispenser.ports.camera_port import CameraCaptureError, CapturedImage

_MIME_BY_EXTENSION = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}


class FileCameraAdapter:
    """Read configured still images as if they were station cameras."""

    def __init__(self, station_images: dict[Station, Path]) -> None:
        self._station_images = dict(station_images)

    def capture(self, station: Station) -> CapturedImage:
        path = self._station_images.get(station)
        if path is None:
            raise CameraCaptureError(
                f"No file-camera image is configured for Slot {station.value}."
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
            station=station,
        )
