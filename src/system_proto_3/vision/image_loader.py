"""
Image loading utilities.
"""

from pathlib import Path
from src.system_proto_3.config.config import SUPPORTED_IMAGE_EXTENSIONS
from src.system_proto_3.models.image_data import ImageData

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
        Load all supported image files from a directory.
        Images are loaded in sorted filename order.
        Args:
            image_directory:
                Directory containing image files.
        Returns:
            List of loaded ImageData objects.
        Raises:
            FileNotFoundError:
                If the directory does not exist.
            NotADirectoryError:
                If the supplied path is not a directory.
        """

        if not image_directory.exists():
            raise FileNotFoundError(f"Image directory does not exist: " f"{image_directory}")

        if not image_directory.is_dir():
            raise NotADirectoryError(f"Path is not a directory: {image_directory}")

        images: list[ImageData] = []

        for image_path in sorted(image_directory.iterdir()):

            if not image_path.is_file():
                continue

            extension = image_path.suffix.lower() 

            if extension not in SUPPORTED_IMAGE_EXTENSIONS:
                continue

            images.append(self.load_image(image_path))

        return images


    def load_image(self, image_path: Path) -> ImageData:
        """
        Load a single image file from disk.
        Args:
            image_path:
                Path to the image file.
        Returns:
            ImageData containing the image metadata and binary data.
        Raises:
            FileNotFoundError:
                If the image does not exist.
            ValueError:
                If the path is not a file or the image format is unsupported.
        """

        if not image_path.exists():
            raise FileNotFoundError(f"Image file does not exist: {image_path}")

        if not image_path.is_file():
            raise ValueError(f"Not a file: {image_path}")

        extension = image_path.suffix.lower()

        if (extension not in SUPPORTED_IMAGE_EXTENSIONS):
            raise ValueError(f"Unsupported image format: " f"{image_path.suffix}")

        return ImageData(
            path=image_path,
            filename=image_path.name,
            extension=extension,
            image_bytes=image_path.read_bytes(),
        )
