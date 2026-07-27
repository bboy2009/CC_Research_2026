import cv2
import numpy as np
from pathlib import Path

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
