"""
Annotation Generator.
Responsible for rendering the Vision results onto
the original image and saving the annotated image.
"""


import cv2
import numpy as np
from pathlib import Path
from src.system_proto_2.config.config import (
    ANNOTATION_BACKGROUND_COLOR,
    ANNOTATION_FONT,
    ANNOTATION_FONT_SCALE,
    ANNOTATION_LINE_THICKNESS,
    ANNOTATION_POLYGON_COLOR,
    ANNOTATION_TEXT_COLOR,
)
from src.system_proto_2.models.image_data import ImageData
from src.system_proto_2.models.measurement import (DetectedPill, MeasurementSession)


class AnnotationGenerator:
    """
    Generates annotated images from Vision results.
    """

    def generate(self, *, image: ImageData, measurement_session: MeasurementSession, output_file: Path) -> None:
        """
        Generates an annotated image.
        """

        canvas = cv2.imdecode(np.frombuffer(image.image_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
        if canvas is None:
            raise FileNotFoundError(f"Could not read image: {image.path}")
        self._draw_detected_pills(canvas=canvas, measurement_session=measurement_session)
        self._save_image(canvas=canvas, output_file=output_file)


    def _draw_detected_pills(self, *, canvas: np.ndarray, measurement_session: MeasurementSession) -> None:
        """
        Draws every detected pill.
        """

        for pill in measurement_session.detected_pills:
            self._draw_detected_pill(canvas=canvas, pill=pill)


    def _draw_detected_pill(self, *, canvas: np.ndarray, pill: DetectedPill) -> None:
        """
        Draws one detected pill.
        """

        if pill.bounding_polygon is None:
            return

        self._draw_polygon(canvas=canvas, polygon=pill.bounding_polygon)
        self._draw_label(canvas=canvas, pill=pill)


    def _draw_polygon(self, *, canvas: np.ndarray, polygon: list[tuple[int, int]]) -> None:
        """
        Draws the pill outline.
        """

        points = np.array(polygon, dtype=np.int32)
        cv2.polylines(canvas, [points], isClosed=True, color=ANNOTATION_POLYGON_COLOR, thickness=ANNOTATION_LINE_THICKNESS)


    def _draw_label(
        self,
        *,
        canvas: np.ndarray,
        pill: DetectedPill,
    ) -> None:
        """
        Draws the pill label.
        """
        if pill.bounding_polygon is None:
            return
        
        x, y = pill.bounding_polygon[0]
        label = (f"#{pill.object_number} " f"{pill.pill_code} " f"{pill.confidence:.0%}")
        self._draw_label_background(canvas=canvas, x=x, y=y, label=label)
        cv2.putText(
            canvas,
            label,
            (x + 3, y - 4),
            ANNOTATION_FONT,
            ANNOTATION_FONT_SCALE,
            ANNOTATION_TEXT_COLOR,
            ANNOTATION_LINE_THICKNESS,
            cv2.LINE_AA,
        )


    def _draw_label_background(self, *, canvas: np.ndarray, x: int, y: int, label: str) -> None:
        """
        Draws the label background.
        """

        (width, height), baseline = cv2.getTextSize(label, ANNOTATION_FONT, ANNOTATION_FONT_SCALE, ANNOTATION_LINE_THICKNESS)
        top_left = (x, y - height - baseline - 6)
        bottom_right = (x + width + 6, y)
        cv2.rectangle(canvas, top_left, bottom_right, ANNOTATION_BACKGROUND_COLOR, thickness=-1)


    def _save_image(self, *, canvas: np.ndarray, output_file: Path) -> None:
        """
        Saves the annotated image.
        """

        output_file.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(output_file), canvas)