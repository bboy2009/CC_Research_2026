"""OpenAI Responses API implementation of the M5 medication-vision provider."""

from __future__ import annotations

import base64
import time
from collections.abc import Mapping, Sequence
from typing import Any, Literal, cast

from openai.types.responses import (
    ResponseInputContentParam,
    ResponseInputItemParam,
)
from pydantic import BaseModel, Field

from medicine_dispenser.adapters.vision.models import (
    CalibrationReference,
    ProviderDetection,
    ProviderInference,
)
from medicine_dispenser.adapters.vision.provider import VisionProviderUnavailable
from medicine_dispenser.ports.camera_port import CapturedImage


class _PointSchema(BaseModel):
    x: float = Field(ge=0.0, le=1.0)
    y: float = Field(ge=0.0, le=1.0)


class _ObjectSchema(BaseModel):
    object_number: int = Field(gt=0)
    pill_type: str = Field(min_length=1)
    confidence: float = Field(ge=0.0, le=1.0)
    bounding_polygon: list[_PointSchema] | None = None


class _ResponseSchema(BaseModel):
    objects: list[_ObjectSchema]


class OpenAIResponsesVisionProvider:
    """Port the validated prototype behavior behind a production adapter boundary."""

    def __init__(
        self,
        *,
        model: str,
        image_detail: str = "high",
        client: Any | None = None,
    ) -> None:
        self._model = model
        if image_detail not in {"low", "high", "auto", "original"}:
            raise ValueError("image_detail must be one of: low, high, auto, original.")
        self._image_detail = cast(
            Literal["low", "high", "auto", "original"],
            image_detail,
        )
        if client is None:
            try:
                from openai import OpenAI
            except ImportError as error:  # pragma: no cover - dependency guard
                raise VisionProviderUnavailable(
                    "The openai package is required for production vision."
                ) from error
            client = OpenAI()
        self._client = client

    def identify(
        self,
        *,
        target_image: CapturedImage,
        references: Sequence[CalibrationReference],
        expected_pill_counts: Mapping[str, int],
    ) -> ProviderInference:
        # The recognition model is intentionally not told the expected counts.
        # Expected contents are used only by the cascade to decide whether the
        # inexpensive primary inference should be escalated.
        del expected_pill_counts

        if not references:
            raise VisionProviderUnavailable("No calibration references were supplied.")

        content: list[ResponseInputContentParam] = [
            {
                "type": "input_text",
                "text": self._prompt(references),
            }
        ]
        for reference in references:
            content.append(
                {
                    "type": "input_text",
                    "text": (
                        "REFERENCE IMAGE — "
                        f"pill_type={reference.pill_type}; "
                        f"description={reference.description}"
                    ),
                }
            )
            content.append(self._image_item(reference.image))
        content.append(
            {
                "type": "input_text",
                "text": (
                    "TARGET IMAGE — classify pills in this image only. "
                    "Do not report objects from reference images."
                ),
            }
        )
        content.append(self._image_item(target_image))

        input_items: list[ResponseInputItemParam] = [
            {
                "type": "message",
                "role": "user",
                "content": content,
            }
        ]

        start = time.perf_counter()
        try:
            response = self._client.responses.parse(
                model=self._model,
                input=input_items,
                text_format=_ResponseSchema,
            )
        except Exception as error:  # SDK/provider failures are normalized at this boundary.
            raise VisionProviderUnavailable("OpenAI vision request failed.") from error
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        parsed = response.output_parsed
        if parsed is None:
            raise VisionProviderUnavailable("OpenAI returned no parsed structured output.")

        detections = tuple(
            ProviderDetection(
                object_number=item.object_number,
                pill_type=item.pill_type.strip(),
                confidence=float(item.confidence),
                bounding_polygon=(
                    None
                    if item.bounding_polygon is None
                    else tuple((float(point.x), float(point.y)) for point in item.bounding_polygon)
                ),
            )
            for item in parsed.objects
        )
        return ProviderInference(
            provider="openai",
            model=self._model,
            detections=detections,
            raw_json=parsed.model_dump_json(),
            processing_time_ms=elapsed_ms,
        )

    def _image_item(self, image: CapturedImage) -> ResponseInputContentParam:
        encoded = base64.b64encode(image.image_bytes).decode("ascii")
        return {
            "type": "input_image",
            "image_url": f"data:{image.mime_type};base64,{encoded}",
            "detail": self._image_detail,
        }

    @staticmethod
    def _prompt(references: Sequence[CalibrationReference]) -> str:
        unique: dict[str, str] = {}
        for reference in references:
            unique[reference.pill_type] = reference.description
        known = "\n".join(
            f"- {pill_type}: {description}" for pill_type, description in sorted(unique.items())
        )
        return f"""You are evaluating a controlled medicine-dispensing device.

Identify every visible pill in the TARGET image using ONLY the calibrated pill types below.

Known pill types:
{known}

Rules:
1. Count each physical pill exactly once.
2. pill_type must exactly match one of the known pill-type strings.
3. confidence is classification confidence from 0.0 to 1.0.
4. bounding_polygon is optional and, when supplied, uses normalized TARGET-image coordinates.
5. Never classify reference-image objects as target objects.
6. Do not invent or infer a medication outside the supplied calibration set.
7. object_number must start at 1 and be unique within the target image.
"""
