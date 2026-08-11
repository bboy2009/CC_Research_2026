"""Vision request model."""

from dataclasses import dataclass
from src.system_proto_3.models.image_data import ImageData
from src.system_proto_3.models.reference_image import LabeledReferenceImage


@dataclass(slots=True)
class VisionRequest:
    prompt: str
    reference_images: list[LabeledReferenceImage]
    target_image: ImageData
