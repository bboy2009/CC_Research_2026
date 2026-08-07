"""
Image loading utilities.
"""

from pathlib import Path
from src.system_proto_2.models.image_data import ImageData

class ImageLoader:
    """
    Loads image files from disk.
    """

    SUPPORTED_EXTENSIONS = {
        ".jpg",
        ".jpeg",
        ".png",
        ".bmp",
        ".tif",
        ".tiff",
        ".webp",
    }

    def load_directory(self, image_directory: Path) -> list[ImageData]:
        """
        Loads all images from a directory. 
        """

        if not image_directory.exists():
            raise FileNotFoundError(f"Image directory does not exist: " f"{image_directory}")

        if not image_directory.is_dir():
            raise NotADirectoryError(image_directory)

        images = []

        for image_path in sorted(image_directory.iterdir()):

            if (image_path.is_file() and image_path.suffix.lower() 
                in self.SUPPORTED_EXTENSIONS):
                images.append(self.load_image(image_path))

        return images


    def load_image(self, image_path: Path) -> ImageData:
        """
        Loads a single image from disk.
        """

        if not image_path.exists():
            raise FileNotFoundError(image_path)

        if not image_path.is_file():
            raise ValueError(f"Not a file: {image_path}")

        if (image_path.suffix.lower() not in self.SUPPORTED_EXTENSIONS):
            raise ValueError(f"Unsupported image format: " f"{image_path.suffix}")

        return ImageData(
            path=image_path,
            filename=image_path.name,
            extension=image_path.suffix.lower(),
            image_bytes=image_path.read_bytes(),
        )