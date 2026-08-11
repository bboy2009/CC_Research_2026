"""Validate a structured vision response and convert it to domain models."""

from __future__ import annotations
import json
from typing import Any
from src.system_proto_3.models.image_data import ImageData
from src.system_proto_3.models.measurement import DetectedPill, MeasurementSession
from src.system_proto_3.vision.exceptions import VisionResponseError
from src.system_proto_3.vision.geometry import create_polygon

VisionResponse = dict[str, Any]


class ResponseParser:
    def parse(
        self,
        *,
        image: ImageData,
        raw_json: str,
        allowed_pill_types: set[str] | None = None,
    ) -> MeasurementSession:

        try:
            data = json.loads(raw_json)

        except json.JSONDecodeError as ex:
            raise VisionResponseError("The Vision model returned invalid JSON.") from ex

        if not isinstance(data, dict):
            raise VisionResponseError("Vision response must be a JSON object.")

        objects = data.get("objects")
        if not isinstance(objects, list):
            raise VisionResponseError("'objects' must be a list.")

        object_numbers: set[int] = set()
        session = MeasurementSession(image_filename=image.filename)
        for obj in objects:
            session.detected_pills.append(
                self._parse_object(
                    obj=obj,
                    object_numbers=object_numbers,
                    allowed_pill_types=allowed_pill_types,
                )
            )
        return session


    def _parse_object(
        self,
        *,
        obj: Any,
        object_numbers: set[int],
        allowed_pill_types: set[str] | None,
    ) -> DetectedPill:
        if not isinstance(obj, dict):
            raise VisionResponseError("Each object must be a JSON object.")

        for field in ("object_number", "pill_type", "confidence"):
            if field not in obj:
                raise VisionResponseError(f"Missing required field '{field}'.")

        number = obj["object_number"]
        if not isinstance(number, int) or isinstance(number, bool) or number <= 0:
            raise VisionResponseError("object_number must be a positive integer.")
        if number in object_numbers:
            raise VisionResponseError(f"Duplicate object_number {number}.")
        object_numbers.add(number)

        pill_type = obj["pill_type"]
        if not isinstance(pill_type, str) or not pill_type.strip():
            raise VisionResponseError("pill_type must be a non-empty string.")
        pill_type = pill_type.strip()
        if allowed_pill_types is not None and pill_type not in allowed_pill_types:
            raise VisionResponseError(f"Unknown pill_type '{pill_type}'.")

        confidence = obj["confidence"]
        if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
            raise VisionResponseError("confidence must be numeric.")
        confidence = float(confidence)
        if not 0.0 <= confidence <= 1.0:
            raise VisionResponseError("confidence must be between 0.0 and 1.0.")

        polygon = self._parse_polygon(polygon=obj.get("bounding_polygon"))
        
        return DetectedPill(
            object_number=number,
            pill_type=pill_type,
            confidence=confidence,
            bounding_polygon=create_polygon(polygon=polygon),
        )


    @staticmethod
    def _parse_polygon(*, polygon: Any) -> list[list[float]] | None:
        """
        Validate a normalized bounding polygon.
        Input format:
            [
                {"x": 0.25, "y": 0.30},
                {"x": 0.40, "y": 0.28},
                ...
            ]
        Output format:
            [
                [0.25, 0.30],
                [0.40, 0.28],
                ...
            ]
        """

        if polygon is None:
            return None

        if not isinstance(polygon, list):
            raise VisionResponseError("bounding_polygon must be a list.")

        if not 10 <= len(polygon) <= 16:
            raise VisionResponseError("bounding_polygon must contain at least three points.")


        normalized_polygon: list[list[float]] = []

        for point in polygon:
            if not isinstance(point, dict):
                raise VisionResponseError("Each polygon point must contain x and y.")

            if ("x" not in point or "y" not in point):
                raise VisionResponseError("Each polygon point must contain x and y.")

            x = point["x"]
            y = point["y"]

            if (isinstance(x, bool) 
                or not isinstance(x, (int, float))
                or isinstance(y, bool)
                or not isinstance(y, (int, float))
            ):
                raise VisionResponseError("Polygon x and y coordinates must be numeric.")

            x = float(x)
            y = float(y)

            if not 0.0 <= x <= 1.0:
                raise VisionResponseError("Polygon x coordinate must be between 0.0 and 1.0.")

            if not 0.0 <= y <= 1.0:
                raise VisionResponseError("Polygon y coordinate must be between 0.0 and 1.0.")

            normalized_polygon.append([x, y])

        return normalized_polygon
