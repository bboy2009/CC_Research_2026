from pathlib import Path
import numpy as np
from src.my_system.features.image_process_openCV.models import (
    DetectorConfig, 
    ProcessingResult,
)
from src.my_system.features.image_process_openCV.config_validator import validate_config
from src.my_system.features.image_process_openCV.image_loader import load_image
from src.my_system.features.image_process_openCV.mask_generator import (
    create_background_and_object_masks, 
    clean_object_mask,
)
from src.my_system.features.image_process_openCV.object_detector import (
    create_watershed_labels,
    extract_objects,
)
from src.my_system.features.image_process_openCV.object_size_calculator import (
    measure_objects,
)
from src.my_system.features.image_process_openCV.output_generator import (
    draw_annotations,
    colorize_watershed_labels,
    normalize_distance_transform,
    save_image,
    save_measurements_csv,
)
from src.my_system.features.image_process_openCV.models import (
    DetectedObject,
    DetectorConfig,
    ProcessingResult,
    SegmentationMethod,
)
from src.my_system.features.image_process_openCV.yolo_segmenter import (
    YoloPillSegmenter,
)
from src.my_system.features.image_process_openCV.mask_generator import(
    clean_object_mask,
    create_background_and_object_masks
)


"""
Orchestrates the complete object-detection and measurement pipeline.
Color legend in the annotated result:
    Magenta: original segmented contour
    Green: simplified tight outline
    Yellow: contour-derived length axis
    Cyan: contour-derived width axis
"""

def _run_watershed_segmentation(
    image: np.ndarray,
    cleaned_object_mask: np.ndarray,
    config: DetectorConfig,
) -> tuple[list[DetectedObject], np.ndarray, np.ndarray]:
    watershed_labels, distance_transform = create_watershed_labels(
        image,
        cleaned_object_mask,
        config,
    )
    objects = extract_objects(watershed_labels, config)
    return objects, watershed_labels, distance_transform
    
def _run_selected_segmentation(
    image: np.ndarray,
    cleaned_object_mask: np.ndarray,
    config: DetectorConfig,
) -> tuple[list[DetectedObject], np.ndarray | None, np.ndarray | None]:

    if config.segmentation_method == SegmentationMethod.WATERSHED:
        return _run_watershed_segmentation(image, cleaned_object_mask, config)

    if config.yolo_model_path is None:
        raise ValueError("yolo model_path is required for YOLO segmentation.")

    segmenter = YoloPillSegmenter(config.yolo_model_path)
    yolo_objects = segmenter.extract_objects(image, config)

    # Hybrid mode: prefer YOLO, but fall back to watershed when 
    # YOLO returns no usable pill instances.
    if yolo_objects: 
        return yolo_objects, None, None

    return _run_watershed_segmentation(image, cleaned_object_mask, config)


def process_image(
    image_path: str | Path,
    output_directory: str | Path = "output",
    config: DetectorConfig | None = None,
    pixels_per_mm: float | None = None,
) -> ProcessingResult:
  
    config = config or DetectorConfig()
    validate_config(config)

    source_path, image = load_image(image_path)
    output_directory = Path(output_directory)

    (background_mask, raw_object_mask) = create_background_and_object_masks(image, config)
    cleaned_object_mask = clean_object_mask(raw_object_mask, config)

    (watershed_labels, distance_transform) = create_watershed_labels(image, cleaned_object_mask, config)
    objects = extract_objects(watershed_labels, config)

    measurements = measure_objects(objects, pixels_per_mm=pixels_per_mm)

    (annotated, contour_overlay) = draw_annotations(image, objects, config)
    distance_image = (normalize_distance_transform(distance_transform))
    watershed_visualization = (colorize_watershed_labels(watershed_labels))

    stem = source_path.stem
    annotated_path = save_image(
        output_directory / f"{stem}_annotated.jpg", 
        annotated, 
        config.jpeg_quality
    )

    background_mask_path = save_image(
        output_directory / f"{stem}_01_background_mask.png",
        background_mask, 
        config.jpeg_quality,
    )

    raw_object_mask_path = save_image(
        output_directory / f"{stem}_02_raw_object_mask.png",
        raw_object_mask,
        config.jpeg_quality,
    )

    cleaned_object_mask_path = save_image(
        output_directory / f"{stem}_03_cleaned_object_mask.png",
        cleaned_object_mask,
        config.jpeg_quality,
    )

    distance_transform_path = save_image(
        output_directory / f"{stem}_04_distance_transform.png",
        distance_image,
        config.jpeg_quality,
    )

    watershed_labels_path = save_image(
        output_directory / f"{stem}_05_watershed_labels.png",
        watershed_visualization,
        config.jpeg_quality,
    )

    contour_overlay_path = save_image(
        output_directory / f"{stem}_06_contour_overlay.jpg",
        contour_overlay,
        config.jpeg_quality,
    )

    measurements_csv_path = (
        save_measurements_csv(
            measurements,
            output_directory / f"{stem}_measurements.csv",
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