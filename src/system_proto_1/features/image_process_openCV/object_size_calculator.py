import cv2
import numpy as np
from src.my_system.features.image_process_openCV.models import (
    ContourDimensions,
    DetectedObject, 
    ObjectMeasurement,
)



# Measure all detected objects.
# Area and perimeter come from the original contour.
#  Length and width come from contour projections along principal axes.
def measure_objects(
    objects: list[DetectedObject],
    pixels_per_mm: float | None = None,
) -> list[ObjectMeasurement]:

    if (pixels_per_mm is not None and pixels_per_mm <= 0):
        raise ValueError("pixels_per_mm must be greater than zero.")

    measurements: list[ObjectMeasurement] = []

    for object_id, detected in enumerate(objects, start=1):

        contour_area_px2 = float(cv2.contourArea(detected.contour))
        contour_perimeter_px = float(cv2.arcLength(detected.contour, closed=True))
        filled_contour_mask = np.zeros_like(detected.mask)
        cv2.drawContours(filled_contour_mask, [detected.contour], -1, 255, cv2.FILLED)
        mask_area_px2 = int(cv2.countNonZero(filled_contour_mask))
        dimensions = measure_contour_dimensions(detected.contour)

        if pixels_per_mm is None:
            area_mm2 = None
            perimeter_mm = None
            length_mm = None
            width_mm = None
        else:
            area_mm2 = (contour_area_px2 / (pixels_per_mm ** 2))
            perimeter_mm = (contour_perimeter_px / pixels_per_mm)
            length_mm = (dimensions.length_px / pixels_per_mm)
            width_mm = (dimensions.width_px / pixels_per_mm)

        measurements.append(
            ObjectMeasurement(
                object_id=object_id, 
                segmentation_method=detected.segmentation_method.value,
                detection_confidence=(
                    round(detected.confidence, 4)
                    if detected.confidence is not None
                    else None
                ),
                contour_area_px2=round(contour_area_px2, 2),
                mask_area_px2=mask_area_px2,
                contour_perimeter_px=round(contour_perimeter_px, 2),
                length_px=round(dimensions.length_px, 2),
                width_px=round(dimensions.width_px, 2),
                angle_degrees=round(dimensions.angle_degrees, 2),
                center_x_px=round(dimensions.center_x_px, 2),
                center_y_px=round(dimensions.center_y_px, 2),
                area_mm2=(round(area_mm2, 2) if area_mm2 is not None else None),
                perimeter_mm=(round(perimeter_mm, 2) if perimeter_mm is not None else None),
                length_mm=(round(length_mm, 2) if length_mm is not None else None),
                width_mm=(round(width_mm, 2) if width_mm is not None else None),
            )
        )
    print_measurements(measurements)
    return measurements



# Print measurements in a readable format.
def print_measurements(
    measurements: list[ObjectMeasurement],
) -> None:
    for measurement in measurements:
        print(
            f"Object {measurement.object_id}: "
            f"method={measurement.segmentation_method}"
            f"area={measurement.contour_area_px2:.2f} px², "
            f"length={measurement.length_px:.2f} px, "
            f"width={measurement.width_px:.2f} px, "
            f"angle={measurement.angle_degrees:.2f}°"
        )



# Measure length, width, center, and angle using PCA projections.
# This avoids relying on a rectangular bounding box for the final object dimensions.
def measure_contour_dimensions(
    contour: np.ndarray,
) -> ContourDimensions:

    if contour is None or len(contour) < 3:
        raise ValueError("Contour must contain at least three points.")

    points = contour.reshape(-1, 2).astype(np.float64)
    center = points.mean(axis=0)
    centered_points = (points - center)
    covariance_matrix = np.cov(centered_points, rowvar=False)
    eigenvalues, eigenvectors = np.linalg.eigh(covariance_matrix)
    order = np.argsort(eigenvalues)[::-1]
    eigenvectors = eigenvectors[:, order]
    major_axis = eigenvectors[:, 0]
    minor_axis = eigenvectors[:, 1]
    major_projection = (centered_points @ major_axis)
    minor_projection = (centered_points @ minor_axis)
    length_px = float(major_projection.max() - major_projection.min())
    width_px = float(minor_projection.max() - minor_projection.min())
    angle_degrees = float(np.degrees(np.arctan2(major_axis[1], major_axis[0])))

    return ContourDimensions(
        center_x_px=float(center[0]),
        center_y_px=float(center[1]),
        length_px=length_px,
        width_px=width_px,
        major_axis_x=float(major_axis[0]),
        major_axis_y=float(major_axis[1]),
        minor_axis_x=float(minor_axis[0]),
        minor_axis_y=float(minor_axis[1]),
        angle_degrees=angle_degrees,
    )