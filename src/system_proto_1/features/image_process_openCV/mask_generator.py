import cv2
import numpy as np
from src.my_system.features.image_process_openCV.models import DetectorConfig


# Detect the blue background in HSV, then invert it to get objects.
def create_background_and_object_masks(
    image: np.ndarray,
    config: DetectorConfig,
) -> tuple[np.ndarray, np.ndarray]:

    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    blurred_hsv = cv2.GaussianBlur(hsv, (config.blur_kernel_size, config.blur_kernel_size), 0)
    lower = np.array(config.blue_lower_hsv, dtype=np.uint8)
    upper = np.array(config.blue_upper_hsv, dtype=np.uint8)
    background_mask = cv2.inRange(blurred_hsv, lower, upper)
    object_mask = cv2.bitwise_not(background_mask)

    return background_mask, object_mask


# Remove small noise and fill small internal gaps.
def clean_object_mask(
    object_mask: np.ndarray,
    config: DetectorConfig,
) -> np.ndarray:

    kernel = cv2.getStructuringElement(
        cv2.MORPH_ELLIPSE,
        (
            config.morphology_kernel_size,
            config.morphology_kernel_size,
        ),
    )

    cleaned = cv2.morphologyEx(
        object_mask, 
        cv2.MORPH_OPEN, 
        kernel, 
        iterations=config.morphology_open_iterations,
    )

    cleaned = cv2.morphologyEx(
        cleaned,
        cv2.MORPH_CLOSE,
        kernel,
        iterations=config.morphology_close_iterations,
    )

    contours, _ = cv2.findContours(cleaned, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    area_filtered_mask = np.zeros_like(cleaned)

    for contour in contours:
        if (cv2.contourArea(contour) >= config.minimum_object_area_px):
            cv2.drawContours(area_filtered_mask, [contour], -1, 255, cv2.FILLED)

    return area_filtered_mask