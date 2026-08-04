# from dataclasses import dataclass
from src.my_system.features.image_process_openCV.models import DetectorConfig, SegmentationMethod

def validate_config(config: DetectorConfig) -> None:
    """
    Validate configuration values before processing an image.
    """

    if not isinstance(config.segmentation_method, SegmentationMethod):
            raise TypeError("segmentation_method must be a SegmentationMethod value."
        )

    if config.blur_kernel_size <= 0 or config.blur_kernel_size % 2 == 0:
        raise ValueError(
            "blur_kernel_size must be a positive odd integer."
        )

    if (
        config.morphology_kernel_size <= 0
        or config.morphology_kernel_size % 2 == 0
    ):
        raise ValueError(
            "morphology_kernel_size must be a positive odd integer."
        )

    if config.minimum_object_area_px <= 0:
        raise ValueError(
            "minimum_object_area_px must be greater than zero."
        )

    if not 0 < config.distance_threshold_ratio < 1:
        raise ValueError(
            "distance_threshold_ratio must be between 0 and 1."
        )

    if config.background_dilation_iterations < 0:
        raise ValueError(
             "background_dilation_iterations cannot be negative"
        )

    if not 0 <= config.yolo_confidence_threshold <=1:
        raise ValueError(
              "yolo_confidence_threshold must be between 0 and 1."
         ) 

    if config.yolo_image_size <=0:
        raise ValueError(
              "yolo_image_size must be greater than zero."
        )

    if config.segmentation_method in {
         SegmentationMethod.YOLO, 
         SegmentationMethod.HYBRID
    }:
        if config.yolo_model_path is None:
            raise ValueError(
                "yolo_model_path must be provided when using YOLO or HYBRID segmentation."
            )

        if not config.yolo_model_path.is_file():
            raise FileNotFoundError(
                 f"Yolo model not found: "
                 f"{config.yolo_model_path.resolve()}"
            )

    if config.contour_epsilon_ratio <= 0:
        raise ValueError(
            "contour_epsilon_ratio must be greater than zero."
        )

    if not 0 <= config.jpeg_quality <= 100:
        raise ValueError(
            "jpeg_quality must be between 0 and 100."
        )