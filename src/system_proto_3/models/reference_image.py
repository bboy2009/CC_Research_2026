"""Reference-image model that preserves the pill-type label for each image."""

from dataclasses import dataclass
from src.system_proto_3.models.image_data import ImageData


@dataclass(slots=True)
class LabeledReferenceImage:
    """One calibration image explicitly associated with a pill type."""

    pill_type: str
    image: ImageData
