"""OpenCV USB-camera adapter for Slot-A/Slot-L still-image capture."""

from datetime import UTC, datetime

from medicine_dispenser.domain.enums import BasePosition
from medicine_dispenser.ports.camera_port import CameraCaptureError, CapturedImage


class OpenCVCameraAdapter:
    """Capture a JPEG frame from a configured camera index per Base Position."""

    def __init__(self, camera_indexes: dict[BasePosition, int], *, jpeg_quality: int = 95) -> None:
        self._camera_indexes = dict(camera_indexes)
        self._jpeg_quality = jpeg_quality

    def capture(self, base_position: BasePosition) -> CapturedImage:
        camera_index = self._camera_indexes.get(base_position)
        if camera_index is None:
            raise CameraCaptureError(
                f"No USB camera index is configured for Base Position {base_position.value}."
            )

        try:
            import cv2
        except ImportError as error:  # pragma: no cover - dependency/environment guard
            raise CameraCaptureError(
                "opencv-python is required for the OpenCV camera adapter."
            ) from error

        camera = cv2.VideoCapture(camera_index)
        try:
            if not camera.isOpened():
                raise CameraCaptureError(f"Unable to open USB camera index {camera_index}.")
            ok, frame = camera.read()
            if not ok or frame is None:
                raise CameraCaptureError(f"Unable to capture from USB camera index {camera_index}.")
            encoded_ok, encoded = cv2.imencode(
                ".jpg",
                frame,
                [int(cv2.IMWRITE_JPEG_QUALITY), self._jpeg_quality],
            )
            if not encoded_ok:
                raise CameraCaptureError("OpenCV failed to encode the captured frame as JPEG.")
            timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
            return CapturedImage(
                filename=f"position_{base_position.value}_{timestamp}.jpg",
                extension=".jpg",
                mime_type="image/jpeg",
                image_bytes=encoded.tobytes(),
                base_position=base_position,
            )
        finally:
            camera.release()
