
from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
import csv

import cv2
import numpy as np


@dataclass(frozen=True)
class DetectorConfig:
    """
    Configuration for blue-background object detection.
    """

    blue_lower_hsv: tuple[int, int, int] = (85, 80, 80)
    blue_upper_hsv: tuple[int, int, int] = (110, 255, 255)

    blur_kernel_size: int = 5
    morphology_kernel_size: int = 3
    morphology_open_iterations: int = 1
    morphology_close_iterations: int = 1

    minimum_object_area_px: float = 5_000.0

    distance_threshold_ratio: float = 0.60
    background_dilation_iterations: int = 2

    contour_epsilon_ratio: float = 0.005
    use_convex_hull_for_outline: bool = True

    jpeg_quality: int = 95


@dataclass
class DetectedObject:
    """
    One object produced by watershed segmentation.
    """

    contour: np.ndarray
    mask: np.ndarray

    x: int
    y: int
    width: int
    height: int

    contour_area_px2: float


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
    distance_transform_path: Path
    watershed_labels_path: Path
    contour_overlay_path: Path
    measurements_csv_path: Path

    object_count: int
    measurements: list[ObjectMeasurement]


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


def load_image(image_path: str | Path) -> tuple[Path, np.ndarray]:
    """
    Load an image from disk.
    """
    source_path = Path(image_path)

    if not source_path.is_file():
        raise FileNotFoundError(
            f"Image file was not found: {source_path.resolve()}"
        )

    image = cv2.imread(str(source_path))

    if image is None:
        raise ValueError(
            f"OpenCV could not read: {source_path.resolve()}"
        )

    return source_path, image


def create_background_and_object_masks(
    image: np.ndarray,
    config: DetectorConfig,
) -> tuple[np.ndarray, np.ndarray]:
    """
    Detect the blue background in HSV, then invert it to get objects.
    """
    hsv = cv2.cvtColor(
        image,
        cv2.COLOR_BGR2HSV,
    )

    blurred_hsv = cv2.GaussianBlur(
        hsv,
        (config.blur_kernel_size, config.blur_kernel_size),
        0,
    )

    lower = np.array(
        config.blue_lower_hsv,
        dtype=np.uint8,
    )

    upper = np.array(
        config.blue_upper_hsv,
        dtype=np.uint8,
    )

    background_mask = cv2.inRange(
        blurred_hsv,
        lower,
        upper,
    )

    object_mask = cv2.bitwise_not(
        background_mask
    )

    return background_mask, object_mask


def clean_object_mask(
    object_mask: np.ndarray,
    config: DetectorConfig,
) -> np.ndarray:
    """
    Remove small noise and fill small internal gaps.
    """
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

    contours, _ = cv2.findContours(
        cleaned,
        cv2.RETR_EXTERNAL,
        cv2.CHAIN_APPROX_SIMPLE,
    )

    area_filtered_mask = np.zeros_like(
        cleaned
    )

    for contour in contours:
        if (
            cv2.contourArea(contour)
            >= config.minimum_object_area_px
        ):
            cv2.drawContours(
                area_filtered_mask,
                [contour],
                -1,
                255,
                cv2.FILLED,
            )

    return area_filtered_mask


def create_watershed_labels(
    image: np.ndarray,
    object_mask: np.ndarray,
    config: DetectorConfig,
) -> tuple[np.ndarray, np.ndarray]:
    """
    Separate touching objects using a distance transform and watershed.
    """
    distance_transform = cv2.distanceTransform(
        object_mask,
        cv2.DIST_L2,
        5,
    )

    maximum_distance = float(
        distance_transform.max()
    )

    if maximum_distance <= 0:
        raise ValueError(
            "No usable foreground objects were detected."
        )

    _, sure_foreground = cv2.threshold(
        distance_transform,
        (
            config.distance_threshold_ratio
            * maximum_distance
        ),
        255,
        cv2.THRESH_BINARY,
    )

    sure_foreground = np.uint8(
        sure_foreground
    )

    kernel = cv2.getStructuringElement(
        cv2.MORPH_ELLIPSE,
        (
            config.morphology_kernel_size,
            config.morphology_kernel_size,
        ),
    )

    sure_background = cv2.dilate(
        object_mask,
        kernel,
        iterations=config.background_dilation_iterations,
    )

    unknown_region = cv2.subtract(
        sure_background,
        sure_foreground,
    )

    _, markers = cv2.connectedComponents(
        sure_foreground
    )

    markers = markers + 1
    markers[unknown_region == 255] = 0

    watershed_result = cv2.watershed(
        image.copy(),
        markers,
    )

    return watershed_result, distance_transform


def extract_objects(
    watershed_labels: np.ndarray,
    config: DetectorConfig,
) -> list[DetectedObject]:
    """
    Convert watershed regions into individual object contours.
    """
    image_height, image_width = (
        watershed_labels.shape
    )

    objects: list[DetectedObject] = []

    for label in np.unique(
        watershed_labels
    ):
        # -1 is a watershed boundary.
        # 1 is the background.
        if label <= 1:
            continue

        region_mask = np.zeros(
            (image_height, image_width),
            dtype=np.uint8,
        )

        region_mask[
            watershed_labels == label
        ] = 255

        contours, _ = cv2.findContours(
            region_mask,
            cv2.RETR_EXTERNAL,
            cv2.CHAIN_APPROX_SIMPLE,
        )

        if not contours:
            continue

        contour = max(
            contours,
            key=cv2.contourArea,
        )

        contour_area = float(
            cv2.contourArea(contour)
        )

        if (
            contour_area
            < config.minimum_object_area_px
        ):
            continue

        x, y, width, height = cv2.boundingRect(
            contour
        )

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


def create_tight_outline(
    contour: np.ndarray,
    config: DetectorConfig,
) -> np.ndarray:
    """
    Create a simplified contour that closely follows the physical object.
    """
    if contour is None or len(contour) < 3:
        raise ValueError(
            "Contour must contain at least three points."
        )

    working_contour = contour

    if config.use_convex_hull_for_outline:
        working_contour = cv2.convexHull(
            contour
        )

    perimeter = cv2.arcLength(
        working_contour,
        closed=True,
    )

    epsilon = (
        config.contour_epsilon_ratio
        * perimeter
    )

    return cv2.approxPolyDP(
        working_contour,
        epsilon,
        closed=True,
    )


def measure_contour_dimensions(
    contour: np.ndarray,
) -> ContourDimensions:
    """
    Measure length, width, center, and angle using PCA projections.

    This avoids relying on a rectangular bounding box for the final
    object dimensions.
    """
    if contour is None or len(contour) < 3:
        raise ValueError(
            "Contour must contain at least three points."
        )

    points = contour.reshape(
        -1,
        2,
    ).astype(np.float64)

    center = points.mean(
        axis=0
    )

    centered_points = (
        points - center
    )

    covariance_matrix = np.cov(
        centered_points,
        rowvar=False,
    )

    eigenvalues, eigenvectors = np.linalg.eigh(
        covariance_matrix
    )

    order = np.argsort(
        eigenvalues
    )[::-1]

    eigenvectors = eigenvectors[
        :,
        order,
    ]

    major_axis = eigenvectors[:, 0]
    minor_axis = eigenvectors[:, 1]

    major_projection = (
        centered_points @ major_axis
    )

    minor_projection = (
        centered_points @ minor_axis
    )

    length_px = float(
        major_projection.max()
        - major_projection.min()
    )

    width_px = float(
        minor_projection.max()
        - minor_projection.min()
    )

    angle_degrees = float(
        np.degrees(
            np.arctan2(
                major_axis[1],
                major_axis[0],
            )
        )
    )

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


def measure_objects(
    objects: list[DetectedObject],
    pixels_per_mm: float | None = None,
) -> list[ObjectMeasurement]:
    """
    Measure all detected objects.

    Area and perimeter come from the original contour.

    Length and width come from contour projections along principal axes.
    """
    if (
        pixels_per_mm is not None
        and pixels_per_mm <= 0
    ):
        raise ValueError(
            "pixels_per_mm must be greater than zero."
        )

    measurements: list[ObjectMeasurement] = []

    for object_id, detected in enumerate(
        objects,
        start=1,
    ):
        contour_area_px2 = float(
            cv2.contourArea(
                detected.contour
            )
        )

        contour_perimeter_px = float(
            cv2.arcLength(
                detected.contour,
                closed=True,
            )
        )

        filled_contour_mask = np.zeros_like(
            detected.mask
        )

        cv2.drawContours(
            filled_contour_mask,
            [detected.contour],
            -1,
            255,
            cv2.FILLED,
        )

        mask_area_px2 = int(
            cv2.countNonZero(
                filled_contour_mask
            )
        )

        dimensions = measure_contour_dimensions(
            detected.contour
        )

        if pixels_per_mm is None:
            area_mm2 = None
            perimeter_mm = None
            length_mm = None
            width_mm = None
        else:
            area_mm2 = (
                contour_area_px2
                / (pixels_per_mm ** 2)
            )

            perimeter_mm = (
                contour_perimeter_px
                / pixels_per_mm
            )

            length_mm = (
                dimensions.length_px
                / pixels_per_mm
            )

            width_mm = (
                dimensions.width_px
                / pixels_per_mm
            )

        measurements.append(
            ObjectMeasurement(
                object_id=object_id,

                contour_area_px2=round(
                    contour_area_px2,
                    2,
                ),

                mask_area_px2=mask_area_px2,

                contour_perimeter_px=round(
                    contour_perimeter_px,
                    2,
                ),

                length_px=round(
                    dimensions.length_px,
                    2,
                ),

                width_px=round(
                    dimensions.width_px,
                    2,
                ),

                angle_degrees=round(
                    dimensions.angle_degrees,
                    2,
                ),

                center_x_px=round(
                    dimensions.center_x_px,
                    2,
                ),

                center_y_px=round(
                    dimensions.center_y_px,
                    2,
                ),

                area_mm2=(
                    round(area_mm2, 2)
                    if area_mm2 is not None
                    else None
                ),

                perimeter_mm=(
                    round(perimeter_mm, 2)
                    if perimeter_mm is not None
                    else None
                ),

                length_mm=(
                    round(length_mm, 2)
                    if length_mm is not None
                    else None
                ),

                width_mm=(
                    round(width_mm, 2)
                    if width_mm is not None
                    else None
                ),
            )
        )

    return measurements


def draw_measurement_axes(
    image: np.ndarray,
    dimensions: ContourDimensions,
) -> None:
    """
    Draw contour-based length and width axes.
    """
    center = np.array(
        [
            dimensions.center_x_px,
            dimensions.center_y_px,
        ],
        dtype=np.float64,
    )

    major_axis = np.array(
        [
            dimensions.major_axis_x,
            dimensions.major_axis_y,
        ],
        dtype=np.float64,
    )

    minor_axis = np.array(
        [
            dimensions.minor_axis_x,
            dimensions.minor_axis_y,
        ],
        dtype=np.float64,
    )

    major_start = center - (
        major_axis
        * dimensions.length_px
        / 2
    )

    major_end = center + (
        major_axis
        * dimensions.length_px
        / 2
    )

    minor_start = center - (
        minor_axis
        * dimensions.width_px
        / 2
    )

    minor_end = center + (
        minor_axis
        * dimensions.width_px
        / 2
    )

    cv2.line(
        image,
        tuple(np.int32(major_start)),
        tuple(np.int32(major_end)),
        (0, 255, 255),
        2,
    )

    cv2.line(
        image,
        tuple(np.int32(minor_start)),
        tuple(np.int32(minor_end)),
        (255, 255, 0),
        2,
    )


def draw_annotations(
    image: np.ndarray,
    objects: list[DetectedObject],
    config: DetectorConfig,
) -> tuple[np.ndarray, np.ndarray]:
    """
    Draw original contours, tight outlines, axes, and object labels.
    """
    annotated = image.copy()
    contour_overlay = image.copy()

    for object_id, detected in enumerate(
        objects,
        start=1,
    ):
        # Original segmentation contour.
        cv2.drawContours(
            annotated,
            [detected.contour],
            -1,
            (255, 0, 255),
            3,
        )

        cv2.drawContours(
            contour_overlay,
            [detected.contour],
            -1,
            (255, 0, 255),
            3,
        )

        # Tight contour-following outline.
        tight_outline = create_tight_outline(
            detected.contour,
            config,
        )

        cv2.drawContours(
            annotated,
            [tight_outline],
            -1,
            (0, 255, 0),
            2,
        )

        dimensions = measure_contour_dimensions(
            detected.contour
        )

        draw_measurement_axes(
            annotated,
            dimensions,
        )

        label = f"Object {object_id}"

        cv2.putText(
            annotated,
            label,
            (
                detected.x,
                max(detected.y - 10, 25),
            ),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.70,
            (0, 0, 255),
            2,
            cv2.LINE_AA,
        )

    return annotated, contour_overlay


def normalize_distance_transform(
    distance_transform: np.ndarray,
) -> np.ndarray:
    """
    Convert a floating-point distance transform to an 8-bit image.
    """
    normalized = cv2.normalize(
        distance_transform,
        None,
        alpha=0,
        beta=255,
        norm_type=cv2.NORM_MINMAX,
    )

    return np.uint8(
        normalized
    )


def colorize_watershed_labels(
    labels: np.ndarray,
) -> np.ndarray:
    """
    Create a visualization of watershed regions.
    """
    height, width = labels.shape

    output = np.zeros(
        (height, width, 3),
        dtype=np.uint8,
    )

    unique_labels = np.unique(
        labels
    )

    for label in unique_labels:
        if label == -1:
            output[
                labels == label
            ] = (255, 255, 255)

        elif label <= 1:
            output[
                labels == label
            ] = (0, 0, 0)

        else:
            # Deterministic pseudo-color per label.
            blue = int(
                (53 * label) % 256
            )

            green = int(
                (97 * label) % 256
            )

            red = int(
                (193 * label) % 256
            )

            output[
                labels == label
            ] = (
                blue,
                green,
                red,
            )

    return output


def save_image(
    output_path: Path,
    image: np.ndarray,
    jpeg_quality: int,
) -> Path:
    """
    Save an image and return its resolved path.
    """
    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    parameters: list[int] = []

    if (
        output_path.suffix.lower()
        in {".jpg", ".jpeg"}
    ):
        parameters = [
            cv2.IMWRITE_JPEG_QUALITY,
            jpeg_quality,
        ]

    success = cv2.imwrite(
        str(output_path),
        image,
        parameters,
    )

    if not success:
        raise IOError(
            f"Could not save image to: {output_path.resolve()}"
        )

    return output_path.resolve()


def save_measurements_csv(
    measurements: list[ObjectMeasurement],
    output_path: Path,
) -> Path:
    """
    Save all measurements to CSV.
    """
    if not measurements:
        raise ValueError(
            "There are no measurements to save."
        )

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    rows = [
        asdict(measurement)
        for measurement in measurements
    ]

    with output_path.open(
        "w",
        encoding="utf-8",
        newline="",
    ) as csv_file:
        writer = csv.DictWriter(
            csv_file,
            fieldnames=rows[0].keys(),
        )

        writer.writeheader()
        writer.writerows(rows)

    return output_path.resolve()


def process_image(
    image_path: str | Path,
    output_directory: str | Path = "output",
    config: DetectorConfig | None = None,
    pixels_per_mm: float | None = None,
) -> ProcessingResult:
    """
    Run the complete object-detection and measurement pipeline.

    Color legend in the annotated result:
        Magenta: original segmented contour
        Green: simplified tight outline
        Yellow: contour-derived length axis
        Cyan: contour-derived width axis
    """
    config = config or DetectorConfig()

    validate_config(config)

    source_path, image = load_image(
        image_path
    )

    output_directory = Path(
        output_directory
    )

    (
        background_mask,
        raw_object_mask,
    ) = create_background_and_object_masks(
        image,
        config,
    )

    cleaned_object_mask = clean_object_mask(
        raw_object_mask,
        config,
    )

    (
        watershed_labels,
        distance_transform,
    ) = create_watershed_labels(
        image,
        cleaned_object_mask,
        config,
    )

    objects = extract_objects(
        watershed_labels,
        config,
    )

    measurements = measure_objects(
        objects,
        pixels_per_mm=pixels_per_mm,
    )

    (
        annotated,
        contour_overlay,
    ) = draw_annotations(
        image,
        objects,
        config,
    )

    distance_image = (
        normalize_distance_transform(
            distance_transform
        )
    )

    watershed_visualization = (
        colorize_watershed_labels(
            watershed_labels
        )
    )

    stem = source_path.stem

    annotated_path = save_image(
        output_directory
        / f"{stem}_annotated.jpg",
        annotated,
        config.jpeg_quality,
    )

    background_mask_path = save_image(
        output_directory
        / f"{stem}_01_background_mask.png",
        background_mask,
        config.jpeg_quality,
    )

    raw_object_mask_path = save_image(
        output_directory
        / f"{stem}_02_raw_object_mask.png",
        raw_object_mask,
        config.jpeg_quality,
    )

    cleaned_object_mask_path = save_image(
        output_directory
        / f"{stem}_03_cleaned_object_mask.png",
        cleaned_object_mask,
        config.jpeg_quality,
    )

    distance_transform_path = save_image(
        output_directory
        / f"{stem}_04_distance_transform.png",
        distance_image,
        config.jpeg_quality,
    )

    watershed_labels_path = save_image(
        output_directory
        / f"{stem}_05_watershed_labels.png",
        watershed_visualization,
        config.jpeg_quality,
    )

    contour_overlay_path = save_image(
        output_directory
        / f"{stem}_06_contour_overlay.jpg",
        contour_overlay,
        config.jpeg_quality,
    )

    measurements_csv_path = (
        save_measurements_csv(
            measurements,
            output_directory
            / f"{stem}_measurements.csv",
        )
    )

    return ProcessingResult(
        annotated_image_path=annotated_path,
        background_mask_path=background_mask_path,
        raw_object_mask_path=raw_object_mask_path,
        cleaned_object_mask_path=cleaned_object_mask_path,
        distance_transform_path=distance_transform_path,
        watershed_labels_path=watershed_labels_path,
        contour_overlay_path=contour_overlay_path,
        measurements_csv_path=measurements_csv_path,
        object_count=len(objects),
        measurements=measurements,
    )


def print_measurements(
    measurements: list[ObjectMeasurement],
) -> None:
    """
    Print measurements in a readable format.
    """
    for measurement in measurements:
        print(
            f"Object {measurement.object_id}: "
            f"area={measurement.contour_area_px2:.2f} px², "
            f"length={measurement.length_px:.2f} px, "
            f"width={measurement.width_px:.2f} px, "
            f"angle={measurement.angle_degrees:.2f}°"
        )


if __name__ == "__main__":
    result = process_image(
        image_path=(
            Path("images")
            / "Pill_B_7_Cropped - Blue.jpg"
        ),
        output_directory="output",

        config=DetectorConfig(
            blue_lower_hsv=(85, 80, 80),
            blue_upper_hsv=(110, 255, 255),

            minimum_object_area_px=5_000.0,

            distance_threshold_ratio=0.60,

            contour_epsilon_ratio=0.005,
            use_convex_hull_for_outline=True,
        ),

        # Replace None with a calibrated value such as 8.25
        # after detecting a ruler or ArUco marker.
        pixels_per_mm=None,
    )

    print(f"Detected objects: {result.object_count}")
    print(f"Annotated image: {result.annotated_image_path}")
    print(f"Measurements CSV: {result.measurements_csv_path}")

    print_measurements(
        result.measurements
    )

