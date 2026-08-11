"""Build the instruction portion of a pill-identification request."""

from src.system_proto_3.models.calibration_set import CalibrationSet
from src.system_proto_3.models.image_data import ImageData
from src.system_proto_3.models.vision_request import VisionRequest


class PromptBuilder:
    def build(
        self,
        *,
        calibration_set: CalibrationSet,
        target_image: ImageData,
    ) -> VisionRequest:
        return VisionRequest(
            prompt=self._build_prompt(calibration_set),
            reference_images=calibration_set.reference_images,
            target_image=target_image,
        )

    def _build_prompt(self, calibration_set: CalibrationSet) -> str:
        known = "\n".join(
            f"- {pill.pill_type}: {pill.description}" for pill in calibration_set.pill_types
        )
        return f"""You are evaluating a controlled medicine-dispensing prototype.

Identify every visible pill in the TARGET image using ONLY the calibrated pill types listed below.
Reference images will be individually labeled before each image.

Known pill types:
{known}

Rules:
1. Count each physical pill exactly once, including touching/partly occluded pills when visibly separable.

2. pill_type MUST be exactly one of the known pill-type strings. Do not invent a new value.

3. confidence is your confidence in the classification of that one detected pill, from 0.0 to 1.0.

4. bounding_polygon is optional. 
   If bounding_polygon is supplied:
   - It should approximately surround the complete visible pill.
   - Use between 10 and 16 polygon points distributed around the visible outer boundary of the pill.
   - Place the points approximately evenly around the pill boundary.
   - Follow the visible shape of the pill as closely as reasonably possible.
   - It does not need to be pixel-perfect.
   - Use normalized TARGET-image coordinates.
   - x = 0.0 represents the left edge of the TARGET image.
   - x = 1.0 represents the right edge of the TARGET image.
   - y = 0.0 represents the top edge of the TARGET image.
   - y = 1.0 represents the bottom edge of the TARGET image.
   - Every x and y value must be between 0.0 and 1.0.
   - Coordinates must refer only to the TARGET image, not to a 
        reference image, crop, thumbnail, or resized image.

5. Do not classify reference images as target objects.

6. Do not guess a medication outside the provided calibration set.

7. object_number must start at 1 and must be unique for every detected pill.
"""
