"""Camera adapter implementations used by production vision."""

from medicine_dispenser.adapters.camera.file_camera import FileCameraAdapter
from medicine_dispenser.adapters.camera.opencv_camera import OpenCVCameraAdapter

__all__ = ["FileCameraAdapter", "OpenCVCameraAdapter"]
