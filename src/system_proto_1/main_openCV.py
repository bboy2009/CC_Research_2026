from pathlib import Path
from src.system_proto_1.features.image_process_openCV.flow_orchestrator import process_image
from src.system_proto_1.features.image_process_openCV.models import (
    DetectorConfig,
    SegmentationMethod,
)
# from src.system_proto_1.features.image_process.preprocess_image_v1 import process_image


if __name__ == "__main__":
    result = process_image(
        image_path=(Path("data/samples/SampleSet03") / "Pill_A_3_BluePaper_Touching_Cropped.jpg"),
        output_directory=Path("data/output"),
        config=DetectorConfig(

            # Set to WATERSHED until a trained best .pt model is available.
            segmentation_method=SegmentationMethod.WATERSHED,
            yolo_model_path=Path("models/pill_segmentation/best.pt"),
            yolo_confidence_threshold=0.40,
            yolo_mask_threshold=0.50,
            yolo_image_size=640,

            blue_lower_hsv=(95, 220, 200),      # original: (85, 80, 80), paper (96, 225, 115)
            blue_upper_hsv=(100, 255, 255),     # original: (110, 255, 255), paper (105, 255, 255)
            blur_kernel_size = 5,               # original: 5
            morphology_kernel_size = 3,         # original: 3
            minimum_object_area_px=25000.0,     # original: 5_000.0
            distance_threshold_ratio=0.50,      # original: 0.60
            contour_epsilon_ratio=0.005,
            # Preserve the exact YOLO mask shape when drawing its outline.
            use_convex_hull_for_outline=False,
        ),

        # Replace None with a calibrated value such as 8.25
        # after detecting a ruler or ArUco marker.
        pixels_per_mm=None,
    )

    print(f"Detected objects: {result.object_count}")
    print(f"Annotated image: {result.annotated_image_path}")
    print(f"Measurements CSV: {result.measurements_csv_path}")

#    print_measurements(result.measurements)


"""
# FOR VERSION 1
def main() -> None:
    processed_path = process_image(
        image_path=Path("data/samples") / "Pill_A_2_B_1_Aruco.jpg",
        blur_kernel_size=5,
        color_mode="GRAY",
    )

    print(f"Saved to: {processed_path}")
"""