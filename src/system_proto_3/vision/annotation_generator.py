"""Render pill detections on the target image."""

import cv2
import numpy as np
from pathlib import Path
from src.system_proto_3.config.config import (
    ANNOTATION_BACKGROUND_COLOR,
    ANNOTATION_FONT,
    ANNOTATION_FONT_SCALE,
    ANNOTATION_LINE_THICKNESS,
    ANNOTATION_POLYGON_COLOR,
    ANNOTATION_TEXT_COLOR,
)
from src.system_proto_3.models.image_data import ImageData
from src.system_proto_3.models.measurement import DetectedPill, MeasurementSession


class AnnotationGenerator:
    def generate(
        self,
        *,
        image: ImageData,
        measurement_session: MeasurementSession,
        output_file: Path,
        overwrite: bool = True,
    ) -> None:

        if output_file.exists() and not overwrite:
            return

        canvas = cv2.imdecode(np.frombuffer(image.image_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
        if canvas is None:
            raise ValueError(f"Could not decode image: {image.path}")

        for pill in measurement_session.detected_pills:
            self._draw_detected_pill(canvas=canvas, pill=pill)

        output_file.parent.mkdir(parents=True, exist_ok=True)
        if not cv2.imwrite(str(output_file), canvas):
            raise OSError(f"Could not write annotation image: {output_file}")


    def _draw_detected_pill(self, *, canvas: np.ndarray, pill: DetectedPill) -> None:

        if not pill.bounding_polygon:
            return

        points = self._polygon_to_pixels(canvas=canvas, polygon=pill.bounding_polygon)

        cv2.polylines(
            canvas,
            [points],
            isClosed=True,
            color=ANNOTATION_POLYGON_COLOR,
            thickness=ANNOTATION_LINE_THICKNESS,
        )

        self._draw_label(
            canvas=canvas,
            pill=pill,
            points=points,
        )


    @staticmethod
    def _polygon_to_pixels(*, canvas: np.ndarray, polygon: list[tuple[float, float]]) -> np.ndarray:
        """
        Convert normalized polygon coordinates to image pixels.
        Normalized coordinate system:
            x = 0.0 -> left edge
            x = 1.0 -> right edge
            y = 0.0 -> top edge
            y = 1.0 -> bottom edge
        """

        height, width = canvas.shape[:2]
        pixel_points: list[list[int]] = []

        for x, y in polygon:
            pixel_x = round(x * (width - 1))
            pixel_y = round(y * (height - 1))

            # Defensive clipping.
            pixel_x = max(0, min(width - 1, pixel_x))
            pixel_y = max(0, min(height - 1, pixel_y))

            pixel_points.append([pixel_x, pixel_y])

        return np.asarray(pixel_points, dtype=np.int32)   


    def _draw_label(self, *, canvas: np.ndarray, pill: DetectedPill, points: np.ndarray) -> None:
        """
        Draw the pill number, type, and confidence near the polygon.
        """

        image_height, image_width = canvas.shape[:2]

        # Use the polygon's upper-left extent rather than assuming that
        # the model's first polygon vertex is a suitable label position.
        x = int(points[:, 0].min())
        y = int(points[:, 1].min())
        label = (f"#{pill.object_number} " f"{pill.pill_type} " f"{pill.confidence:.0%}")

        (text_width, text_height), baseline = cv2.getTextSize(
            label,
            ANNOTATION_FONT,
            ANNOTATION_FONT_SCALE,
            ANNOTATION_LINE_THICKNESS,
        )

        # Prefer putting the label above the polygon.
        label_y = y - 6
        minimum_text_y = (text_height + baseline + 6)

        # If there is not enough room above the polygon,
        # put the label slightly below its top edge.
        if label_y < minimum_text_y:
            label_y = (y + text_height + baseline + 8)

        label_y = max(minimum_text_y, min(image_height - 1, label_y))

        x = max(0, min(image_width - 1, x))

        top_left = (
            x, 
            max(0, label_y - text_height - baseline - 6)
        )

        bottom_right = (
            min(image_width - 1, x + text_width + 6),
            min(image_height - 1, label_y),
        )

        cv2.rectangle(canvas, top_left, bottom_right, ANNOTATION_BACKGROUND_COLOR, thickness=-1)

        cv2.putText(
            canvas,
            label,
            (x + 3, max(text_height + 1, label_y - 4)),
            ANNOTATION_FONT,
            ANNOTATION_FONT_SCALE,
            ANNOTATION_TEXT_COLOR,
            ANNOTATION_LINE_THICKNESS,
            cv2.LINE_AA,
        )
    