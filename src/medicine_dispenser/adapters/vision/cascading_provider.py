"""Two-stage medication vision using confidence and expected-content mismatch."""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Mapping, Sequence

from medicine_dispenser.adapters.vision.models import (
    CalibrationReference,
    ProviderInference,
)
from medicine_dispenser.adapters.vision.provider import MedicationVisionProvider
from medicine_dispenser.ports.camera_port import CapturedImage


class CascadingVisionProvider:
    """Use Luna first and escalate uncertain or mismatched results to GPT-5.6.

    The fallback result is always authoritative whenever escalation occurs.
    """

    def __init__(
        self,
        *,
        primary: MedicationVisionProvider,
        fallback: MedicationVisionProvider,
        fallback_confidence_threshold: float,
    ) -> None:
        if not 0.0 <= fallback_confidence_threshold <= 1.0:
            raise ValueError("fallback_confidence_threshold must be between 0.0 and 1.0.")
        self._primary = primary
        self._fallback = fallback
        self._fallback_confidence_threshold = fallback_confidence_threshold

    def identify(
        self,
        *,
        target_image: CapturedImage,
        references: Sequence[CalibrationReference],
        expected_pill_counts: Mapping[str, int],
    ) -> ProviderInference:
        primary_result = self._primary.identify(
            target_image=target_image,
            references=references,
            expected_pill_counts=expected_pill_counts,
        )
        reasons = self._fallback_reasons(
            primary_result,
            expected_pill_counts=expected_pill_counts,
        )

        if not reasons:
            return self._wrap_result(
                selected=primary_result,
                primary=primary_result,
                fallback=None,
                fallback_reasons=(),
                expected_pill_counts=expected_pill_counts,
            )

        fallback_result = self._fallback.identify(
            target_image=target_image,
            references=references,
            expected_pill_counts=expected_pill_counts,
        )
        return self._wrap_result(
            selected=fallback_result,
            primary=primary_result,
            fallback=fallback_result,
            fallback_reasons=reasons,
            expected_pill_counts=expected_pill_counts,
        )

    def _fallback_reasons(
        self,
        inference: ProviderInference,
        *,
        expected_pill_counts: Mapping[str, int],
    ) -> tuple[str, ...]:
        reasons: list[str] = []

        if any(
            detection.confidence < self._fallback_confidence_threshold
            for detection in inference.detections
        ):
            reasons.append("low_confidence")

        detected_counts = _pill_counts(inference)
        if detected_counts != dict(sorted(expected_pill_counts.items())):
            reasons.append("mismatch")

        return tuple(reasons)

    def _wrap_result(
        self,
        *,
        selected: ProviderInference,
        primary: ProviderInference,
        fallback: ProviderInference | None,
        fallback_reasons: tuple[str, ...],
        expected_pill_counts: Mapping[str, int],
    ) -> ProviderInference:
        attempts = {
            "strategy": "confidence-or-mismatch-fallback",
            "fallback_confidence_threshold": self._fallback_confidence_threshold,
            "fallback_used": fallback is not None,
            "fallback_reasons": list(fallback_reasons),
            "selected_model": selected.model,
            "expected_pill_counts": dict(sorted(expected_pill_counts.items())),
            "primary": _inference_metadata(primary),
            "fallback": None if fallback is None else _inference_metadata(fallback),
        }

        processing_time_ms = primary.processing_time_ms
        if fallback is not None:
            processing_time_ms += fallback.processing_time_ms

        return ProviderInference(
            provider="openai-cascade",
            model=selected.model,
            detections=selected.detections,
            raw_json=json.dumps(attempts, sort_keys=True),
            processing_time_ms=processing_time_ms,
        )


def _pill_counts(inference: ProviderInference) -> dict[str, int]:
    counts = Counter(detection.pill_type for detection in inference.detections)
    return dict(sorted(counts.items()))


def _inference_metadata(inference: ProviderInference) -> dict[str, object]:
    return {
        "provider": inference.provider,
        "model": inference.model,
        "processing_time_ms": inference.processing_time_ms,
        "raw_json": inference.raw_json,
        "detected_pill_counts": _pill_counts(inference),
        "minimum_detection_confidence": (
            None
            if not inference.detections
            else min(detection.confidence for detection in inference.detections)
        ),
    }
