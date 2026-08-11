"""OpenAI-backed vision adapter. This is the only module that imports the OpenAI SDK."""

from __future__ import annotations
import base64
import time
from typing import Any, cast
from openai import OpenAI, OpenAIError
from openai.types.responses import ResponseInputItemParam
from src.system_proto_3.config.config import (
    OPENAI_IMAGE_MIME_TYPES,
    VISION_IMAGE_DETAIL,
    VISION_MODEL,
)
from src.system_proto_3.models.image_data import ImageData
from src.system_proto_3.models.vision_request import VisionRequest
from src.system_proto_3.models.vision_response_schema import VisionResponseSchema
from src.system_proto_3.models.vision_result import VisionResult
from src.system_proto_3.vision.exceptions import VisionRequestError, VisionResponseError
from src.system_proto_3.vision.response_parser import ResponseParser

OpenAIContent = list[dict[str, Any]]
OpenAIInput = list[ResponseInputItemParam]


class VisionEngine:
    """
    OpenAI-backed implementation of the image-identification engine.
    Responsibilities:
        - Validate requests before sending them to OpenAI.
        - Build OpenAI-compatible multimodal requests.
        - Send reference and target images to the configured Vision model.
        - Receive structured output using VisionResponseSchema.
        - Pass the structured result to ResponseParser for domain validation.
    This class intentionally contains no database persistence or output-file
    generation logic.
    """

    def __init__(
        self,
        *,
        client: OpenAI | None = None,
        response_parser: ResponseParser | None = None,
    ) -> None:
        """
        Initialize the Vision engine.
        Args:
            client:
                Optional OpenAI client. Primarily useful for testing.
            response_parser:
                Optional ResponseParser. 
                Primarily useful for dependency injection and testing.
        """
        
        self._client = client or OpenAI()
        self._response_parser = response_parser or ResponseParser()


    def identify(self, *, request: VisionRequest) -> VisionResult:
        """
        Identify pills in the target image.
        The request contains:
            - the prompt,
            - one or more labeled reference images,
            - the target image to analyze.
        Args:
            request:
                VisionRequest describing the analysis operation.
        Returns:
            VisionResult containing the parsed measurement session,
            raw structured response, model name, and processing time.
        Raises:
            VisionRequestError:
                If the request is invalid or the OpenAI request fails.
            VisionResponseError:
                If OpenAI does not return parsed structured output.
        """

        self._validate_request(request=request)

        openai_input = self._build_openai_request(request=request)

        start_time = time.perf_counter()
        try:
            response = self._client.responses.parse(
                model=VISION_MODEL,
                input=openai_input,
                text_format=VisionResponseSchema,
            )
        except OpenAIError as ex:
            raise VisionRequestError("Failed to execute Vision request.") from ex

        elapsed_ms = int((time.perf_counter() - start_time) * 1000)
        parsed = response.output_parsed
        if parsed is None:
            raise VisionResponseError("Vision provider returned no parsed structured output.")
        raw_json = parsed.model_dump_json()
        allowed_pill_types = {ref.pill_type for ref in request.reference_images}
        measurement_session = self._response_parser.parse(
            image=request.target_image,
            raw_json=raw_json,
            allowed_pill_types=allowed_pill_types,
        )
        return VisionResult(
            measurement_session=measurement_session,
            raw_json=raw_json,
            model=VISION_MODEL,
            processing_time_ms=elapsed_ms,
        )


    def _build_openai_request(self, *, request: VisionRequest) -> OpenAIInput:
        """
        Build the multimodal OpenAI Responses API input.
        Reference images are explicitly labeled with their pill_type.
        The final image is explicitly marked as the target image.
        Args:
            request:
                Vision request containing prompt, reference images,
                and target image.
        Returns:
            OpenAI-compatible response input.
        """

        content: OpenAIContent = [self._build_text_input(text=request.prompt)]

        for reference in request.reference_images:
            content.append(
                self._build_text_input(text=f"REFERENCE IMAGE — pill_type={reference.pill_type}")
            )
            content.append(self._build_image_input(image=reference.image))

        content.append(self._build_text_input(text=
            "TARGET IMAGE — detect and classify pills in this image only. "
            "Do not report objects from the reference images."
        ))

        content.append(self._build_image_input(image=request.target_image))

        return cast(OpenAIInput, [{"role": "user", "content": content}])


    @staticmethod
    def _build_text_input(*, text: str) -> dict[str, Any]:
        """
        Build an OpenAI text content item.
        """
        return {"type": "input_text", "text": text}


    @staticmethod
    def _build_image_input(*, image: ImageData) -> dict[str, Any]:
        """
        Build an OpenAI image content item.
        The image bytes are encoded as a base64 data URL.
        Args:
            image:
                ImageData containing the image bytes and extension.
        Returns:
            Dictionary representing an OpenAI input_image item.
        Raises:
            VisionRequestError:
                If the image is empty or its file format cannot be sent
                directly to OpenAI.
        """
        extension = image.extension.lower()

        if extension not in OPENAI_IMAGE_MIME_TYPES:
            raise VisionRequestError("Image format cannot be sent directly to OpenAI: " f"{extension}")

        if not image.image_bytes:
            raise VisionRequestError(f"Image contains no image data: {image.filename}")

        mime_type = OPENAI_IMAGE_MIME_TYPES[extension]
        encoded_image = base64.b64encode(image.image_bytes).decode("utf-8")
        image_url = (f"data:{mime_type};base64,{encoded_image}")

        return {
            "type": "input_image",
            "image_url": image_url,
            "detail": VISION_IMAGE_DETAIL,
        }


    @staticmethod
    def _validate_request(*, request: VisionRequest) -> None:
        """
        Validate a Vision request before making an API call.
        Raises:
            VisionRequestError:
                If required request information is missing.
        """

        if not request.prompt.strip():
            raise VisionRequestError("Vision request prompt cannot be empty.")

        if not request.reference_images:
            raise VisionRequestError("At least one reference image is required.")

        if not request.target_image.image_bytes:
            raise VisionRequestError("Target image contains no image data.")

        for reference in request.reference_images:

            if not reference.pill_type.strip():
                raise VisionRequestError("Reference image pill_type cannot be empty.")

            if not reference.image.image_bytes:
                raise VisionRequestError(
                    "Reference image contains no image data "
                    f"for pill_type={reference.pill_type}."
                )

