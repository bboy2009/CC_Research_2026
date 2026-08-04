import cv2
import numpy as np
from src.my_system.features.image_process_openCV.models import (
    DetectorConfig, 
    DetectedObject,
    SegmentationMethod,
)



# Separate touching objects using a distance transform and watershed.
def create_watershed_labels(
    image: np.ndarray,
    object_mask: np.ndarray,
    config: DetectorConfig,
) -> tuple[np.ndarray, np.ndarray]:

    if image.ndim != 3 or image.shape[2] != 3:
        raise ValueError("image must be a 3-channel BGR image.")

    if object_mask.ndim != 2:
        raise ValueError("object_mask must be a 2D array.")

    if image.shape[:2] != object_mask.shape:
        raise ValueError("image and object_mask must have the same height and width.")

    # Ensure the masi is binary unit8: 
    # background = 0 and foreground = 255.
    binary_mask = np.where(object_mask > 0, 255, 0).astype(np.uint8)

    distance_transform = cv2.distanceTransform(binary_mask, cv2.DIST_L2, 5)
    maximum_distance = float(distance_transform.max())
    if maximum_distance <= 0:
        raise ValueError("No usable foreground objects were detected.")
    
    _, foreground = cv2.threshold(
        distance_transform,
        (config.distance_threshold_ratio * maximum_distance),
        255,
        cv2.THRESH_BINARY,
    )

    # threshold() returns a float32 array because distance_transform is float32. 
    # connectedComponents() and cv2.subtract() requires uint8 mask.
    foreground = foreground.astype(np.uint8)

    kernel = cv2.getStructuringElement(
        cv2.MORPH_ELLIPSE,
        (
            config.morphology_kernel_size,
            config.morphology_kernel_size,
        ),
    )

    exp_background = cv2.dilate(binary_mask, kernel, iterations=config.background_dilation_iterations)
    unknown_region = cv2.subtract(exp_background, foreground)
    _, markers = cv2.connectedComponents(foreground)
    markers = markers + 1
    markers[unknown_region == 255] = 0
    watershed_result = cv2.watershed(image.copy(), markers)

    return watershed_result, distance_transform



# Convert watershed regions into individual object contours.
def extract_objects(
    watershed_labels: np.ndarray,
    config: DetectorConfig,
) -> list[DetectedObject]:
    image_height, image_width = (watershed_labels.shape)

    objects: list[DetectedObject] = []

    for label in np.unique(watershed_labels):
        # -1 is a watershed boundary.
        # 1 is the background.
        if label <= 1:
            continue

        region_mask = np.zeros((image_height, image_width), dtype=np.uint8)
        region_mask[watershed_labels == label] = 255
        contours, _ = cv2.findContours(region_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            continue
        contour = max(contours, key=cv2.contourArea)
        contour_area = float(cv2.contourArea(contour))
        if (contour_area < config.minimum_object_area_px):
            continue
        x, y, width, height = cv2.boundingRect(contour)
        objects.append(
            DetectedObject(
                contour=contour,
                mask=region_mask,
                x=x,
                y=y,
                width=width,
                height=height,
                contour_area_px2=contour_area,
            )
        )

    objects.sort(
        key=lambda item: (
            item.y,
            item.x,
        )
    )

    return objects