"""Persist production vision evidence without coupling application workflows to files."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from medicine_dispenser.adapters.vision.models import ProviderInference
from medicine_dispenser.ports.camera_port import CapturedImage
from medicine_dispenser.ports.vision_port import DetectedMedication, VerificationDecision


class VisionEvidenceStore:
    """Write target image, provider response, decision metadata, and optional annotation."""

    def __init__(self, root_directory: Path, *, generate_annotation: bool = True) -> None:
        self._root_directory = root_directory
        self._generate_annotation = generate_annotation

    def save(
        self,
        *,
        image: CapturedImage,
        expected_counts: dict[int, int],
        detected: tuple[DetectedMedication, ...],
        decision: VerificationDecision,
        inference: ProviderInference | None,
        message: str,
    ) -> str:
        now = datetime.now(UTC)
        session = (
            self._root_directory
            / now.strftime("%Y%m%d")
            / (now.strftime("%H%M%S%f") + "_" + uuid4().hex[:8])
        )
        session.mkdir(parents=True, exist_ok=False)

        target_path = session / f"target{image.extension}"
        target_path.write_bytes(image.image_bytes)

        metadata = {
            "created_at": now.isoformat(),
            "base_position": image.base_position.value,
            "decision": decision.value,
            "message": message,
            "expected_counts": {str(key): value for key, value in sorted(expected_counts.items())},
            "detected": [
                {
                    "object_number": item.object_number,
                    "medication_id": item.medication_id,
                    "pill_type": item.pill_type,
                    "confidence": item.confidence,
                    "bounding_polygon": item.bounding_polygon,
                }
                for item in detected
            ],
            "provider": None if inference is None else inference.provider,
            "model": None if inference is None else inference.model,
            "processing_time_ms": (None if inference is None else inference.processing_time_ms),
            "raw_provider_json": None if inference is None else inference.raw_json,
        }
        (session / "inspection.json").write_text(
            json.dumps(metadata, indent=2, sort_keys=True),
            encoding="utf-8",
        )

        if self._generate_annotation and detected:
            self._write_annotation(session, image, detected)

        return str(session.resolve())

    @staticmethod
    def _write_annotation(
        session: Path,
        image: CapturedImage,
        detected: tuple[DetectedMedication, ...],
    ) -> None:
        try:
            import cv2
            import numpy as np
        except ImportError:  # pragma: no cover - optional rendering environment
            return

        raw = np.frombuffer(image.image_bytes, dtype=np.uint8)
        frame = cv2.imdecode(raw, cv2.IMREAD_COLOR)
        if frame is None:
            return
        height, width = frame.shape[:2]
        for item in detected:
            polygon = item.bounding_polygon
            if polygon:
                points = np.array(
                    [
                        [
                            max(0, min(width - 1, round(x * (width - 1)))),
                            max(0, min(height - 1, round(y * (height - 1)))),
                        ]
                        for x, y in polygon
                    ],
                    dtype=np.int32,
                )
                cv2.polylines(frame, [points], True, (255, 0, 255), 2)
                x0, y0 = int(points[0][0]), int(points[0][1])
            else:
                x0, y0 = 8, 24 + item.object_number * 22
            label = f"{item.pill_type} {item.confidence:.2f}"
            cv2.putText(
                frame,
                label,
                (x0, max(18, y0)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                (0, 0, 0),
                2,
                cv2.LINE_AA,
            )
        cv2.imwrite(str(session / "annotation.jpg"), frame)
