from __future__ import annotations

import json
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, TypeVar
from openai import OpenAI
from src.system_proto_1.features.image_process_GenAI.image_loader import encode_image_as_data_url
from src.system_proto_1.features.image_process_GenAI.models import AnalysisResult, AppConfig


ANALYSIS_PROMPT = """
Analyze the supplied image as an object-detection and visual-grouping task.

Identify every visible medicine object, including tablets, hard capsules,
and softgel capsules. Number objects top-to-bottom, then left-to-right when
objects are at approximately the same vertical level. Group objects by visual
appearance: dosage form, dominant color, transparency, size, and shape.

Return ONLY valid JSON using exactly this structure:
{
  "object_count": 0,
  "objects": [
    {
      "object_id": 1,
      "visual_type_id": "A",
      "visual_type_name": "descriptive category",
      "dosage_form": "tablet|hard_capsule|softgel_capsule|unknown",
      "dominant_color": "description",
      "shape": "description",
      "transparent": false,
      "touching_other_objects": false,
      "touching_object_ids": [],
      "visible_imprint": null,
      "confidence": 0.0
    }
  ],
  "visual_types": [
    {
      "visual_type_id": "A",
      "visual_type_name": "descriptive category",
      "object_ids": [1],
      "count": 1
    }
  ],
  "scene_notes": {
    "background": "description",
    "ruler_present": false,
    "expected_manual_review": false,
    "review_reason": null
  }
}

Requirements:
- Count each physical pill or capsule exactly once.
- Treat touching objects as separate when visually distinguishable.
- Do not count shadows, reflections, rulers, or background items.
- Do not infer medication identity or dosage from appearance alone.
- confidence must be between 0 and 1.
- Return JSON only, without Markdown fences.
""".strip()


T = TypeVar("T")


def call_with_retries(
    function: Callable[[], T],
    config: AppConfig,
) -> T:
    """Call an API function with incremental retry delays."""

    last_error: Exception | None = None

    for attempt in range(1, config.max_retries + 1):
        try:
            return function()
        except Exception as error:
            last_error = error

            if attempt == config.max_retries:
                break

            delay = config.retry_delay_seconds * attempt
            print(
                f"Request failed: {error}; retrying in {delay:.1f}s",
                file=sys.stderr,
            )
            time.sleep(delay)

    assert last_error is not None
    raise last_error


def parse_json_response(text: str) -> AnalysisResult:
    """Parse and validate JSON returned by the vision model."""

    cleaned = text.strip()

    if cleaned.startswith("```"):
        lines = cleaned.splitlines()[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()

    try:
        result = json.loads(cleaned)
    except json.JSONDecodeError as error:
        raise ValueError(
            f"Vision model returned invalid JSON:\n{cleaned}"
        ) from error

    if not isinstance(result, dict):
        raise ValueError("Vision model response must be a JSON object.")

    required = {"object_count", "objects", "visual_types", "scene_notes"}
    missing = required - set(result)

    if missing:
        raise ValueError(f"Missing JSON fields: {sorted(missing)}")

    if result["object_count"] != len(result["objects"]):
        raise ValueError("object_count does not match objects length.")

    return result


def identify_objects(
    client: OpenAI,
    image_path: Path,
    config: AppConfig,
) -> AnalysisResult:
    """Identify and group pill objects in one image."""

    data_url = encode_image_as_data_url(image_path)

    def request() -> Any:
        return client.responses.create(
            model=config.vision_model,
            input=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "input_text",
                            "text": ANALYSIS_PROMPT,
                        },
                        {
                            "type": "input_image",
                            "image_url": data_url,
                            "detail": "high",
                        },
                    ],
                }
            ],
        )

    response = call_with_retries(request, config)

    if not response.output_text:
        raise RuntimeError("Vision model returned no text.")

    return parse_json_response(response.output_text)