import cv2
import torch
import numpy as np
from pathlib import Path
from ultralytics import YOLO
from ultralytics.engine.results import Results
from src.my_system.features.image_process_openCV.models import (
    DetectedObject,
    DetectorConfig,
    SegmentationMethod,
)


class YoloPillSegmenter:
    """Convert YOLO instance masks into the project's DetectedObject model."""

    def __init__(self, model_path: str | Path) -> None:
        model_path = Path(model_path)

        if not model_path.is_file():
            raise FileNotFoundError(
                f"YOLO model was not found: {model_path.resolve()}"
            )

        self.model = YOLO(str(model_path))

    def extract_objects(
        self,
        image: np.ndarray,
        config: DetectorConfig,
    ) -> list[DetectedObject]:
        if image.ndim != 3 or image.shape[2] != 3:
            raise ValueError("image must be a 3-channel BGR image.")

        results = self.model.predict(
            source=image,
            conf=config.yolo_confidence_threshold,
            imgsz=config.yolo_image_size,
            retina_masks=True,
            device=config.yolo_device,
            verbose=False,
        )

        results = list(results)

        if not results:
            return []

        result = results[0]

        if not isinstance(result, Results):
            return []

        if result.masks is None or result.boxes is None:
            return []

        masks_data = result.masks.data

        if isinstance(masks_data, torch.Tensor):
            raw_masks = masks_data.detach().cpu().numpy()
        else:
            raw_masks = np.asarray(masks_data)

        if isinstance(result.boxes.conf, torch.Tensor):
            confidences = result.boxes.conf.detach().cpu().numpy()
        else:
            confidences = np.asarray(result.boxes.conf)

        if isinstance(result.boxes.cls, torch.Tensor):
            class_ids = result.boxes.cls.detach().cpu().numpy().astype(int)
        else:
            class_ids = np.asarray(result.boxes.cls).astype(int)

        image_height, image_width = image.shape[:2]
        objects: list[DetectedObject] = []

        for raw_mask, confidence, class_id in zip(
            raw_masks,
            confidences,
            class_ids,
        ):
            binary_mask = self._create_binary_mask(
                raw_mask=raw_mask,
                image_width=image_width,
                image_height=image_height,
                threshold=config.yolo_mask_threshold,
            )

            contour = self._find_largest_contour(binary_mask)

            if contour is None:
                continue

            contour_area = float(cv2.contourArea(contour))

            if contour_area < config.minimum_object_area_px:
                continue

            x, y, width, height = cv2.boundingRect(contour)

            objects.append(
                DetectedObject(
                    contour=contour,
                    mask=binary_mask,
                    x=x,
                    y=y,
                    width=width,
                    height=height,
                    contour_area_px2=contour_area,
                    confidence=float(confidence),
                    class_id=int(class_id),
                    segmentation_method=SegmentationMethod.YOLO,
                )
            )

        objects.sort(key=lambda detected: (detected.y, detected.x))
        return objects

    @staticmethod
    def _create_binary_mask(
        raw_mask: np.ndarray,
        image_width: int,
        image_height: int,
        threshold: float,
    ) -> np.ndarray:
        if raw_mask.shape != (image_height, image_width):
            raw_mask = cv2.resize(
                raw_mask,
                (image_width, image_height),
                interpolation=cv2.INTER_LINEAR,
            )

        return np.where(raw_mask >= threshold, 255, 0).astype(np.uint8)

    @staticmethod
    def _find_largest_contour(
        binary_mask: np.ndarray,
    ) -> np.ndarray | None:
        contours, _ = cv2.findContours(
            binary_mask,
            cv2.RETR_EXTERNAL,
            cv2.CHAIN_APPROX_SIMPLE,
        )

        if not contours:
            return None

        return max(contours, key=cv2.contourArea)