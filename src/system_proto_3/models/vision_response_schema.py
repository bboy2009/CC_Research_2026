"""Structured output schema returned by the vision model."""

from pydantic import BaseModel, Field


class NormalizedPointSchema(BaseModel):
    """
    One normalized point relative to the target image.
    x:
        0.0 = left edge
        1.0 = right edge
    y:
        0.0 = top edge
        1.0 = bottom edge
    """

    x: float = Field(ge=0.0, le=1.0)
    y: float = Field(ge=0.0, le=1.0,)


class VisionObjectSchema(BaseModel):
    object_number: int = Field(gt=0)
    pill_type: str = Field(min_length=1)
    confidence: float = Field(ge=0.0, le=1.0)
    bounding_polygon: (
        list[NormalizedPointSchema] | None
        ) = Field(default=None, min_length=10, max_length=16)

class VisionResponseSchema(BaseModel):
    objects: list[VisionObjectSchema]
