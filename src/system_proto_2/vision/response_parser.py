"""
Vision Response Parser.

Responsible for:
1. Parsing raw JSON returned by the Vision model.
2. Validating the structure and values of the response.
3. Converting validated response data into domain models.

This module does not know anything about the OpenAI SDK.
"""

from __future__ import annotations
import json
from typing import Any
from src.system_proto_2.models.image_data import ImageData
from src.system_proto_2.models.measurement import (
    DetectedPill,
    MeasurementSession,
)
from src.system_proto_2.vision.exceptions import VisionResponseError
from src.system_proto_2.vision.geometry import create_polygon


VisionObject = dict[str, Any]
VisionResponse = dict[str, Any]


class ResponseParser:
    """
    Parses and validates responses returned by the Vision provider.
    """

    def parse(self, *, image: ImageData, raw_json: str) -> MeasurementSession:
        """
        Parses a raw Vision response and converts it into a MeasurementSession.
        
        Args:
            image:
                Image that was analyzed.
            raw_json:
                Raw JSON string returned by the Vision provider.

        Returns:
            MeasurementSession containing the detected pills.

        Raises:
            VisionResponseError:
                If the response is invalid or does not conform to
                the expected structure.
        """

        data = self._parse_json(raw_json=raw_json)
        self._validate_response(data=data)
        return self._create_measurement_session(image_filename=image.filename, data=data)


    def _parse_json(self, *, raw_json: str) -> VisionResponse:
        """
        Converts the raw JSON response into a Python dictionary.
        """

        try:
            data = json.loads(raw_json)

        except json.JSONDecodeError as ex:
            raise VisionResponseError(
                "The Vision model returned invalid JSON."
            ) from ex

        if not isinstance(data, dict):
            raise VisionResponseError(
                "Vision response must be a JSON object."
            )

        return data


    def _validate_response(self, *, data: VisionResponse) -> None:
        """
        Validates the structure and values of the Vision response.
        """

        if "objects" not in data:
            raise VisionResponseError("Vision response does not contain an 'objects' field.")

        objects = data["objects"]

        if not isinstance(objects, list):
            raise VisionResponseError("'objects' must be a list.")

        object_numbers: set[int] = set()

        for obj in objects:
            self._validate_object(obj=obj, object_numbers=object_numbers)


    def _validate_object(self, *, obj: Any, object_numbers: set[int]) -> None:
        """
        Validates one detected object.
        """

        if not isinstance(obj, dict):
            raise VisionResponseError("Each object must be a JSON object.")

        required_fields = ("object_number", "pill_code", "confidence")

        for field in required_fields:
            if field not in obj:
                raise VisionResponseError(f"Missing required field '{field}'.")

        self._validate_object_number(object_number=obj["object_number"], object_numbers=object_numbers)
        self._validate_pill_code(pill_code=obj["pill_code"])
        self._validate_confidence(confidence=obj["confidence"])
        self._validate_polygon(polygon=obj.get("bounding_polygon"))


    def _validate_object_number(self, *, object_number: Any, object_numbers: set[int]) -> None:
        """
        Validates an object's sequence number.
        """

        if not isinstance(object_number, int):
            raise VisionResponseError("object_number must be an integer.")

        if object_number <= 0:
            raise VisionResponseError("object_number must be greater than zero.")

        if object_number in object_numbers:
            raise VisionResponseError(f"Duplicate object_number {object_number}.")

        object_numbers.add(object_number)


    def _validate_pill_code(self, *, pill_code: Any) -> None:
        """
        Validates the pill classification code.
        """

        if not isinstance(pill_code, str):
            raise VisionResponseError("pill_code must be a string.")

        if not pill_code.strip():
            raise VisionResponseError("pill_code must not be empty.")


    def _validate_confidence(self, *, confidence: Any) -> None:
        """
        Validates the confidence score.
        """

        if not isinstance(confidence, (int, float)):
            raise VisionResponseError("confidence must be numeric.")

        if confidence < 0.0 or confidence > 1.0:
            raise VisionResponseError("confidence must be between 0.0 and 1.0.")


    def _validate_polygon(self, *, polygon: Any) -> None:
        """
        Validates an optional bounding polygon.
        """

        if polygon is None:
            return

        if not isinstance(polygon, list):
            raise VisionResponseError("bounding_polygon must be a list.")

        if len(polygon) < 3:
            raise VisionResponseError("bounding_polygon must contain at least three points.")

        for point in polygon:

            if not isinstance(point, list):
                raise VisionResponseError("Each bounding polygon point must be a list.")

            if len(point) != 2:
                raise VisionResponseError("Each bounding polygon point must contain exactly two coordinates.")

            x, y = point

            if not isinstance(x, (int, float)):
                raise VisionResponseError("Bounding polygon x-coordinate must be numeric.")

            if not isinstance(y, (int, float)):
                raise VisionResponseError("Bounding polygon y-coordinate must be numeric.")


    def _create_measurement_session(self, *, image_filename: str, data: VisionResponse) -> MeasurementSession:
        """
        Creates a MeasurementSession from a validated response.
        """

        session = MeasurementSession(image_filename=image_filename)
        for obj in data["objects"]:
            detected_pill = self._create_detected_pill(obj=obj)
            session.detected_pills.append(detected_pill)

        return session


    def _create_detected_pill(self, *, obj: VisionObject) -> DetectedPill:
        """
        Creates one DetectedPill domain object.
        """

        return DetectedPill(
            object_number=obj["object_number"],
            pill_code=obj["pill_code"].strip(),
            confidence=float(obj["confidence"]),
            bounding_polygon=create_polygon(polygon=obj.get("bounding_polygon")),
        )