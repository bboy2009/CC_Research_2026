"""
Image domain model.
"""

from dataclasses import dataclass
from pathlib import Path


@dataclass(slots=True)
class ImageData:
    """
    Represents an image loaded from disk.
    This class is passed throughout the Vision module so 
    downstream components do not need to perform file I/O.
    """

    path: Path
    filename: str
    extension: str
    image_bytes: bytes