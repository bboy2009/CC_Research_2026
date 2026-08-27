"""Application-neutral camera capture contract used by production vision adapters."""

from dataclasses import dataclass
from typing import Protocol

from medicine_dispenser.domain.enums import BasePosition


@dataclass(frozen=True, slots=True)
class CapturedImage:
    """Binary image captured for one fixed device slot."""

    filename: str
    extension: str
    mime_type: str
    image_bytes: bytes
    base_position: BasePosition


class CameraCaptureError(RuntimeError):
    """Raised when a camera cannot provide a usable image."""


class CameraPort(Protocol):
    """Capture one image from the camera observing a fixed base slot."""

    def capture(self, base_position: BasePosition) -> CapturedImage: ...
