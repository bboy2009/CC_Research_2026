"""
Vision Engine.
Responsible for:
1. Building OpenAI Vision requests
2. Executing the Vision requests
3. Measuring execution time
4. Delegating response parsing
This is the only class in the application that knows about the OpenAI SDK.
"""

from __future__ import annotations
import base64
import time
import json
from typing import (Any, cast)
from openai import (OpenAI, OpenAIError)
from openai.types.responses import ResponseInputItemParam
from src.system_proto_2.config.config import VISION_MODEL
from src.system_proto_2.models.image_data import ImageData
from src.system_proto_2.models.vision_request import VisionRequest
from src.system_proto_2.models.vision_result import VisionResult
from src.system_proto_2.models.measurement import (DetectedPill, MeasurementSession)
from src.system_proto_2.vision.exceptions import (VisionRequestError, VisionResponseError)
from src.system_proto_2.vision.geometry import create_polygon


VisionObject = dict[str, Any]
VisionResponse = dict[str, Any]
OpenAIContent = list[dict[str, Any]]
OpenAIInput = list[ResponseInputItemParam]


class VisionEngine:
    """
    Executes Vision requests using OpenAI.
    """

    def __init__(self, *, client: OpenAI | None = None) -> None:
        self._client = client or OpenAI()


    def identify(self, *, request: VisionRequest) -> VisionResult:
        """
        Executes one Vision request.
        """

        start_time = time.perf_counter()
        response = self._execute_request(request=request)
        elapsed_ms = int((time.perf_counter() - start_time) * 1000)
        raw_json = response.output_text
        measurement_session = (self._parse_response(image=request.target_image, raw_json=raw_json))

        return VisionResult(
            measurement_session=measurement_session,
            raw_json=raw_json,
            model=VISION_MODEL,
            processing_time_ms=elapsed_ms,
        )


    def _execute_request(self, request: VisionRequest):
        """
        Executes the request to the AI provider.
        """
        try:
            return self._client.responses.create(
                model=VISION_MODEL,
                input=self._build_openai_request(request=request),
            )
        except OpenAIError as ex:
            raise VisionRequestError("Failed to execute Vision request.") from ex


    def _build_openai_request(self, request: VisionRequest) -> OpenAIInput:
        """
        Builds the input for the OpenAI Responses API.
        """
        content: OpenAIContent = []
        content.append(self._build_text_input(text=request.prompt))

        for image in request.reference_images:
            content.append(self._build_image_input(image=image))

        content.append(self._build_image_input(image=request.target_image))

        response_input = [
            {
                "role": "user",
                "content": content,
            }
        ]

        return cast(OpenAIInput, response_input)


    def _build_text_input(self, *, text: str) -> dict[str, Any]:
        """
        Creates an OpenAI input_text item.
        """

        return{
            "type": "input_text",
            "text": text,
        }


    def _build_image_input(self, image: ImageData) -> dict[str, Any]:
        """
        Converts ImageData into an OpenAI input_image object.
        """

        encoded = base64.b64encode(image.image_bytes).decode("utf-8")

        mime_type = image.extension.lstrip(".")

        return {
            "type": "input_image",
            "image_url": (f"data:image/{mime_type};base63,{encoded}"),
            "detail": "high",
        }


    def _parse_response(self, *, image: ImageData, raw_json: str) -> MeasurementSession:
        """
        Parses and validates the JSON returned by the Vision model.
        """

        data = self._parse_json(raw_json=raw_json)
        self._validate_response(data=data)
        return self._create_measurement_session(image_filename=image.filename, data=data)


    def _parse_json(self, *, raw_json: str) -> VisionResponse:
        """
        Converts the raw JSON string returned by the Vision model into a Python dictionary.
        """

        try:
            data = json.loads(raw_json)
        except json.JSONDecodeError as ex:
            raise VisionResponseError("The Vision model returned invalid JSON.") from ex

        if not isinstance(data, dict):
            raise VisionResponseError("Vision response must be a JSON object.")

        return data


    def _validate_response(self, *, data: VisionResponse) -> None:
        """
        Performs structural validation of the Vision response.
        """

        if "objects" not in data:
            raise VisionResponseError("Vision response does not contain an 'objects' field.")

        objects = data["objects"]
        if not isinstance(objects, list):
            raise VisionResponseError("'objects' must be a list.")

        object_numbers: set[int] = set()

        for obj in objects:

            if not isinstance(obj, dict):
                raise VisionResponseError("Each object must be a JSON object.")

            required_fields = ("object_number", "pill_type", "confidence")
            for field in required_fields:
                if field not in obj:
                    raise VisionResponseError(f"Missing required field " f"{field}.")

            object_number = obj["object_number"]
            if object_number in object_numbers:
                raise VisionResponseError(f"Duplicate object_number " f"{object_number}.")
            object_numbers.add(object_number)

            confidence = obj["confidence"]
            if not isinstance(confidence, (int, float)):
                raise VisionResponseError("Confidence must be numeric.")
            if confidence < 0.0 or confidence > 1.0:
                raise VisionResponseError("Confidence must be between 0.0 and 1.0.")

            polygon = obj.get("bounding_polygon")
            if polygon is None:
                continue
            if not isinstance(polygon, list):
                raise VisionResponseError("Bounding_polygon must be a list.")
            if len(polygon) < 3:
                raise VisionResponseError("Bounding_polygon must contain at least three points.")
            for point in polygon:
                if (not isinstance(point, list) or len(point) != 2):
                    raise VisionResponseError("Invalid polygon point.")


    def _create_measurement_session(self, *, image_filename: str, data: VisionResponse) -> MeasurementSession:
        """
        Creates a MeasurementSession from a validated Vision response.
        """

        session = MeasurementSession(image_filename=image_filename)

        for obj in data["objects"]:
            detected_pill = self._create_detected_pill(obj=obj)
            session.detected_pills.append(detected_pill)

        return session        

    def _create_detected_pill(self, *, obj: VisionObject) -> DetectedPill:
        """
        Creates one DetectedPill from a validated Vision object.
        """

        return DetectedPill(
            object_number=int(obj["object_number"]),
            pill_code=str(obj["pill_code"]),
            confidence=float(obj["confidence"]),
            bounding_polygon=create_polygon(polygon=obj.get("bounding_polygon")),
        )