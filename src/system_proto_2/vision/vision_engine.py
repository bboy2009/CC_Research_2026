"""
Vision Engine.
Responsible for:
1. Building OpenAI Vision requests.
2. Executing Vision requests.
3. Measuring execution time.
4. Delegating response parsing.
This is the only class in the application that knows about the OpenAI SDK.
"""

from __future__ import annotations
import base64
import time
from typing import Any, cast
from openai import OpenAI, OpenAIError
from openai.types.responses import ResponseInputItemParam
from src.system_proto_2.config.config import VISION_MODEL
from src.system_proto_2.models.image_data import ImageData
from src.system_proto_2.models.vision_request import VisionRequest
from src.system_proto_2.models.vision_result import VisionResult
from src.system_proto_2.vision.exceptions import VisionRequestError
from src.system_proto_2.vision.response_parser import ResponseParser


OpenAIContent = list[dict[str, Any]]
OpenAIInput = list[ResponseInputItemParam]


class VisionEngine:
    """
    Executes Vision requests using OpenAI.
    VisionEngine is responsible only for communication with the
    OpenAI API and delegates interpretation of the returned response
    to ResponseParser.
    """

    def __init__(
        self,
        *,
        client: OpenAI | None = None,
        response_parser: ResponseParser | None = None,
    ) -> None:
        """
        Initializes the Vision engine.
        Args:
            client:
                Optional OpenAI client. Primarily useful for dependency
                injection and testing.
            response_parser:
                Optional ResponseParser. If not provided, a default
                ResponseParser instance is created.
        """

        self._client = client or OpenAI()
        self._response_parser = response_parser or ResponseParser()


    def identify(self, *, request: VisionRequest) -> VisionResult:
        """
        Executes one Vision request and returns the parsed result.
        """

        start_time = time.perf_counter()
        response = self._execute_request(request=request)
        elapsed_ms = int((time.perf_counter() - start_time) * 1000)
        raw_json = response.output_text
        measurement_session = self._response_parser.parse(
            image=request.target_image,
            raw_json=raw_json,
        )

        return VisionResult(
            measurement_session=measurement_session,
            raw_json=raw_json,
            model=VISION_MODEL,
            processing_time_ms=elapsed_ms,
        )


    def _execute_request(self, *, request: VisionRequest):
        """
        Executes the request to the AI provider.
        Raises:
            VisionRequestError:
                If the OpenAI API request cannot be completed.
        """

        try:
            return self._client.responses.create(
                model=VISION_MODEL,
                input=self._build_openai_request(request=request),
            )

        except OpenAIError as ex:
            raise VisionRequestError("Failed to execute Vision request.") from ex


    def _build_openai_request(self, *, request: VisionRequest) -> OpenAIInput:
        """
        Builds the input payload for the OpenAI Responses API.
        """

        content: OpenAIContent = []

        # Add the text prompt first.
        content.append(self._build_text_input(text=request.prompt))

        # Add calibration/reference images.
        for image in request.reference_images:
            content.append(self._build_image_input(image=image))

        # Add the target image last.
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

        return {
            "type": "input_text",
            "text": text,
        }


    def _build_image_input(self, *, image: ImageData) -> dict[str, Any]:
        """
        Converts ImageData into an OpenAI input_image item.
        """

        encoded = base64.b64encode(image.image_bytes).decode("utf-8")
        mime_type = image.extension.lstrip(".")

        return {
            "type": "input_image",
            "image_url": (f"data:image/{mime_type};base64,{encoded}"),
            "detail": "high",
        }