import numpy as np
from pathlib import Path
from dataclasses import dataclass
from enum import Enum



class SegmentationMethod(str, Enum):
    WATERSHED = "watershed"
    YOLO = "yolo"
    HYBRID = "hybrid"



@dataclass(frozen=True)
class DetectorConfig:
    """
    Configuration for fill detection, segmentation, and measurement.
    """

    segmentation_method: SegmentationMethod = SegmentationMethod.WATERSHED

    # OpenCV background segmentation settings (blue background)
    blue_lower_hsv: tuple[int, int, int] = (85, 80, 80)    
    blue_upper_hsv: tuple[int, int, int] = (110, 255, 255)

    blur_kernel_size: int = 5
    morphology_kernel_size: int = 3
    morphology_open_iterations: int = 1
    morphology_close_iterations: int = 1

    minimum_object_area_px: float = 5_000.0

    # Watershed settings instance-segmentation settings
    distance_threshold_ratio: float = 0.60
    background_dilation_iterations: int = 2

    # YOLO instance-segmentation settings
    yolo_model_path: Path | None = None
    yolo_confidence_threshold: float = 0.40
    yolo_mask_threshold: float = 0.50
    yolo_image_size: int = 640
    yolo_device: str | int | None = None

    # Drawing and output
    contour_epsilon_ratio: float = 0.005
    use_convex_hull_for_outline: bool = True
    jpeg_quality: int = 95



@dataclass
class DetectedObject:
    """
    One object produced by instance-segmentation method.
    """

    contour: np.ndarray
    mask: np.ndarray

    x: int
    y: int
    width: int
    height: int

    contour_area_px2: float

    confidence: float | None = None
    class_id: int | None = None
    segmentation_method: SegmentationMethod = SegmentationMethod.WATERSHED



@dataclass(frozen=True)
class ContourDimensions:
    """
    Length and width derived from the object contour using PCA.
    """

    center_x_px: float
    center_y_px: float

    length_px: float
    width_px: float

    major_axis_x: float
    major_axis_y: float

    minor_axis_x: float
    minor_axis_y: float

    angle_degrees: float



@dataclass(frozen=True)
class ObjectMeasurement:
    """
    Measurements for one detected object.
    Pixel measurements are always available.
    Physical measurements are available only when pixels_per_mm
    is supplied.
    """

    object_id: int
    segmentation_method: str
    detection_confidence: float | None

    contour_area_px2: float
    mask_area_px2: int
    contour_perimeter_px: float

    length_px: float
    width_px: float
    angle_degrees: float

    center_x_px: float
    center_y_px: float

    area_mm2: float | None
    perimeter_mm: float | None
    length_mm: float | None
    width_mm: float | None



@dataclass(frozen=True)
class ProcessingResult:
    """
    Paths and measurements produced by the processing pipeline.
    """

    annotated_image_path: Path
    background_mask_path: Path
    raw_object_mask_path: Path
    cleaned_object_mask_path: Path
    distance_transform_path: Path | None
    watershed_labels_path: Path | None
    contour_overlay_path: Path
    measurements_csv_path: Path

    object_count: int
    measurements: list[ObjectMeasurement]