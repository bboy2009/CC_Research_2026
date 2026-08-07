"""
Prompt builder.

Responsible for constructing the complete request
that will be sent to the Vision Engine.
"""

from src.system_proto_2.models.calibration_set import CalibrationSet
from src.system_proto_2.models.image_data import ImageData
from src.system_proto_2.models.vision_request import VisionRequest


class PromptBuilder:
    """
    Builds a VisionRequest.
    """

    def build(
        self,
        *,
        calibration_set: CalibrationSet,
        target_image: ImageData,
    ) -> VisionRequest:

        prompt = self._build_prompt(calibration_set)

        return VisionRequest(
            prompt=prompt,
            reference_images=calibration_set.reference_images,
            target_image=target_image,
        )


    def _build_prompt(self, calibration_set: CalibrationSet) -> str:

        lines = [
            "You are an expert pharmaceutical identification system.",
            "",
            "Your task is to identify every pill visible in the target image.",
            "",

            "Reference images are provided before the target image.",
            "Use the reference images as the primary source for identification.",
            "Use the pill descriptions only as supplementary information.",
            "",

            "Requirements:",
            "1. Count every pill exactly once.",
            "2. Group identical pills.",
            "3. If uncertain, choose the closest matching pill type.",
            "4. Return confidence between 0.0 and 1.0.",
            "5. Estimate the pill outline using a polygon.",
            "",

            "Known pill types:",
            "",
        ]

        for pill in calibration_set.pill_types:
            lines.append(f"{pill.code}")
            lines.append(f"{pill.description}")
            lines.append("")

        lines.extend(
            [
                "Return ONLY valid JSON.",
                "",
                "{",
                '  "objects": [',
                "    {",

                '      "object_number": 1,',
                '      "pill_type": "PARA500",',
                '      "confidence": 0.98,',

                '      "bounding_polygon": [',
                "        [100,120],",
                "        [125,110],",
                "        [145,118],",
                "        [140,145],",
                "        [110,150]",
                "      ]",
                "    }",
                "  ]",
                "}",
            ]
        )
        return "\n".join(lines)