from pathlib import Path
from features.image_process.preprocess_image import process_image


def main() -> None:
    processed_path = process_image(
        image_path=Path("data/samples") / "Pill_A_2_B_1_Aruco.jpg",
        blur_kernel_size=5,
        color_mode="GRAY",
    )

    print(f"Saved to: {processed_path}")