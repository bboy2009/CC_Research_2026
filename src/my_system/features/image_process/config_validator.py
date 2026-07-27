from dataclasses import dataclass
from src.my_system.features.image_process.models import DetectorConfig

def validate_config(config: DetectorConfig) -> None:
    """
    Validate configuration values.
    """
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

    if config.contour_epsilon_ratio <= 0:
        raise ValueError(
            "contour_epsilon_ratio must be greater than zero."
        )

    if not 0 <= config.jpeg_quality <= 100:
        raise ValueError(
            "jpeg_quality must be between 0 and 100."
        )