"""
Vision request model.
"""

from dataclasses import dataclass
from src.system_proto_2.models.image_data import ImageData


@dataclass(slots=True)
class VisionRequest:
    """
    Complete request sent to the Vision Engine.
    """

    prompt: str
    reference_images: list[ImageData]
    target_image: ImageData