import cv2
import csv
import numpy as np
from pathlib import Path
from dataclasses import asdict
from src.my_system.features.image_process.models import (
    DetectorConfig,
    ContourDimensions,
    DetectedObject,
    ObjectMeasurement,
)
from src.my_system.features.image_process.object_size_calculator import measure_contour_dimensions


# Create a simplified contour that closely follows the physical object.
def create_tight_outline(
    contour: np.ndarray,
    config: DetectorConfig,
) -> np.ndarray:

    if contour is None or len(contour) < 3:
        raise ValueError("Contour must contain at least three points.")

    working_contour = contour

    if config.use_convex_hull_for_outline:
        working_contour = cv2.convexHull(contour)

    perimeter = cv2.arcLength(working_contour, closed=True)
    epsilon = (config.contour_epsilon_ratio * perimeter)

    return cv2.approxPolyDP(working_contour, epsilon, closed=True)



# Draw contour-based length and width axes.
def draw_measurement_axes(
    image: np.ndarray,
    dimensions: ContourDimensions,
) -> None:

    center = np.array([dimensions.center_x_px, dimensions.center_y_px], dtype=np.float64)
    major_axis = np.array([dimensions.major_axis_x, dimensions.major_axis_y], dtype=np.float64)
    minor_axis = np.array([dimensions.minor_axis_x, dimensions.minor_axis_y], dtype=np.float64)
    major_start = center - (major_axis * dimensions.length_px / 2)
    major_start = tuple(map(int, np.rint(major_start)))
    major_end = center + (major_axis * dimensions.length_px / 2)
    major_end = tuple(map(int, np.rint(major_end)))
    minor_start = center - (minor_axis * dimensions.width_px / 2)
    minor_start = tuple(map(int, np.rint(minor_start)))
    minor_end = center + (minor_axis * dimensions.width_px / 2)
    minor_end = tuple(map(int, np.rint(minor_end)))

    cv2.line(image, major_start, major_end, (0, 255, 255), 2)
    cv2.line(image, minor_start, minor_end, (255, 255, 0), 2)



# Draw original contours, tight outlines, axes, and object labels.
def draw_annotations(
    image: np.ndarray,
    objects: list[DetectedObject],
    config: DetectorConfig,
) -> tuple[np.ndarray, np.ndarray]:

    annotated = image.copy()
    contour_overlay = image.copy()

    for object_id, detected in enumerate(objects, start=1):

        # Original segmentation contour.
        cv2.drawContours(annotated, [detected.contour], -1, (255, 0, 255), 3)
        cv2.drawContours(contour_overlay, [detected.contour], -1, (255, 0, 255), 3)

        # Tight contour-following outline.
        tight_outline = create_tight_outline(detected.contour, config)
        cv2.drawContours(annotated, [tight_outline], -1, (0, 255, 0), 2)

        dimensions = measure_contour_dimensions(detected.contour)
        draw_measurement_axes(annotated, dimensions)

        label = f"Object {object_id}"
        cv2.putText(
            annotated,
            label,
            (detected.x, max(detected.y - 10, 25)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.70,
            (0, 0, 255),
            2,
            cv2.LINE_AA,
        )

    return annotated, contour_overlay



# Create a visualization of watershed regions.
def colorize_watershed_labels(
    labels: np.ndarray,
) -> np.ndarray:

    height, width = labels.shape
    output = np.zeros((height, width, 3), dtype=np.uint8)
    unique_labels = np.unique(labels)

    for label in unique_labels:
        if label == -1:
            output[labels == label] = (255, 255, 255)
        elif label <= 1:
            output[labels == label] = (0, 0, 0)
        else:
            # Deterministic pseudo-color per label.
            blue = int((53 * label) % 256)
            green = int((97 * label) % 256)
            red = int((193 * label) % 256)
            output[labels == label] = (blue, green, red)

    return output



"""
# Convert a floating-point distance transform to an 8-bit image.

def normalize_distance_transform(distance_transform: np.ndarray) -> np.ndarray:
    normalized = cv2.normalize(distance_transform, None, alpha=0, beta=255, norm_type=cv2.NORM_MINMAX)
    
    return np.uint8(normalized)
"""



# Convert a floating-point distance transform to an 8-bit image.
def normalize_distance_transform(
    distance_transform: np.ndarray,
) -> np.ndarray:
    normalized = np.zeros(distance_transform.shape, dtype=np.float32)
    normalized = cv2.normalize(distance_transform, normalized, 0, 255, cv2.NORM_MINMAX)
    return normalized.astype(np.uint8)



# Save an image and return its resolved path.
def save_image(
    output_path: Path,
    image: np.ndarray,
    jpeg_quality: int,
) -> Path:
    
    output_path.parent.mkdir(parents=True, exist_ok=True)
    parameters: list[int] = []

    if (output_path.suffix.lower() in {".jpg", ".jpeg"}):
        parameters = [cv2.IMWRITE_JPEG_QUALITY, jpeg_quality]

    success = cv2.imwrite(str(output_path), image, parameters)

    if not success:
        raise IOError(f"Could not save image to: {output_path.resolve()}")

    return output_path.resolve()



# Save all measurements to CSV.
def save_measurements_csv(
    measurements: list[ObjectMeasurement],
    output_path: Path,
) -> Path:

    if not measurements:
        raise ValueError("There are no measurements to save.")

    output_path.parent.mkdir(parents=True, exist_ok=True)

    rows = [asdict(measurement) for measurement in measurements]

    with output_path.open("w", encoding="utf-8", newline="") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    return output_path.resolve()