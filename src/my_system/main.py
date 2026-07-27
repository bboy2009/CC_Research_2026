from pathlib import Path
from src.my_system.features.image_process.flow_orchestrator import process_image
from src.my_system.features.image_process.models import DetectorConfig

# from my_system.features.image_process.preprocess_image_v1 import process_image


if __name__ == "__main__":
    result = process_image(
        image_path=(Path("data/samples/SampleSet02") / "Pill_D_3_Cropped.jpg"),
        output_directory=Path("data/output"),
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