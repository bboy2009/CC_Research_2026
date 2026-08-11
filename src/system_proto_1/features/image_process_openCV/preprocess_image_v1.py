from pathlib import Path
import cv2
import numpy as np


def process_image(
    image_path: str | Path,
    blur_kernel_size: int = 5,
    color_mode: str = "GRAY",
    min_object_area: float = 500.0,
) -> tuple[Path, int]:
    
    source_path = Path(image_path)

    if not source_path.exists():
        raise FileNotFoundError(f"Image file not found: {source_path.resolve()}")
    if not source_path.is_file():
        raise ValueError(f"Provided path is not a file: {source_path.resolve()}")

    image = cv2.imread(str(source_path))

    if image is None:
        raise ValueError(f"Failed to read image from: {source_path.resolve()}") 

    if blur_kernel_size % 2 == 0 or blur_kernel_size <= 0:
        raise ValueError("blur_kernel_size must be a positive odd integer.")

    normalized_mode = color_mode.upper()

    if normalized_mode == "HSV":
        image = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
        blurred_image = cv2.GaussianBlur(image, (blur_kernel_size, blur_kernel_size), 0)
        output_image = cv2.cvtColor(blurred_image, cv2.COLOR_HSV2BGR)
        suffix = "_hsv"
    elif normalized_mode == "GRAY":
        image = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        blurred_image = cv2.GaussianBlur(image, (blur_kernel_size, blur_kernel_size), 0)
        output_image = cv2.cvtColor(blurred_image, cv2.COLOR_GRAY2BGR)
        suffix = "_gray"    
    else:
        raise ValueError(f"Unsupported color mode: {color_mode}. Supported modes are 'HSV' and 'GRAY'.")

    output_directory = Path("data/output/preprocess_image")        
    output_directory.mkdir(parents=True, exist_ok=True)
    output_path = output_directory / f"processed_{source_path.stem}{suffix}.jpg"
    success = cv2.imwrite(str(output_path), output_image, [cv2.IMWRITE_JPEG_QUALITY, 95])
    if not success:
        raise IOError(f"Could not save processed image to {output_path.resolve()}")

    _, binary_mask = cv2.threshold(blurred_image, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    morphology_kernel = np.ones((3, 3), np.uint8)
    binary_mask = cv2.morphologyEx(binary_mask, cv2.MORPH_OPEN, morphology_kernel, iterations=1)
    binary_mask = cv2.morphologyEx(binary_mask, cv2.MORPH_OPEN, morphology_kernel, iterations=2)
    contours, _ = cv2.findContours(binary_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    contours = sorted(contours, key=lambda contour: cv2.boundingRect(contour)[0])

    annotated_image = image.copy()
    object_count = 0
    for contour in contours:
        contour_area = cv2.contourArea(contour)

        if contour_area < min_object_area:
            continue

        x, y, width, height = cv2.boundingRect(contour)
        cv2.rectangle(annotated_image, (x, y), (x + width, y + height), (0, 255, 0), 2)
        object_count += 1

   
    suffix = "_annotated"
    output_path = output_directory / f"processed_{source_path.stem}{suffix}.jpg"
    success = cv2.imwrite(str(output_path), annotated_image, [cv2.IMWRITE_JPEG_QUALITY, 95])
    if not success:
        raise IOError(f"Could not save processed image to {output_path.resolve()}")

    return output_path.resolve(), object_count

     
processed_path, object_count = process_image(
    image_path=Path("data/samples") / "Pill_B_7_Cropped.jpg",
    blur_kernel_size=5,
    color_mode="GRAY",
    min_object_area=10.0,
)


print(f"Annotated image saved to: {processed_path}")
print(f"Number of objects detected: {object_count}")
