from __future__ import annotations

import json
from collections.abc import Mapping, Sequence

from medicine_dispenser.adapters.vision.cascading_provider import CascadingVisionProvider
from medicine_dispenser.adapters.vision.models import (
    CalibrationReference,
    ProviderDetection,
    ProviderInference,
)
from medicine_dispenser.domain.enums import BasePosition
from medicine_dispenser.ports.camera_port import CapturedImage


class _Provider:
    def __init__(self, inference: ProviderInference) -> None:
        self.inference = inference
        self.calls = 0

    def identify(
        self,
        *,
        target_image: CapturedImage,
        references: Sequence[CalibrationReference],
        expected_pill_counts: Mapping[str, int],
    ) -> ProviderInference:
        del target_image, references, expected_pill_counts
        self.calls += 1
        return self.inference


def _image() -> CapturedImage:
    return CapturedImage(
        filename="target.jpg",
        extension=".jpg",
        mime_type="image/jpeg",
        image_bytes=b"target",
        base_position=BasePosition.A,
    )


def _inference(
    model: str,
    pills: tuple[tuple[str, float], ...],
    latency: int,
) -> ProviderInference:
    return ProviderInference(
        provider="openai",
        model=model,
        detections=tuple(
            ProviderDetection(
                object_number=index,
                pill_type=pill_type,
                confidence=confidence,
            )
            for index, (pill_type, confidence) in enumerate(pills, start=1)
        ),
        raw_json=f'{{"model":"{model}"}}',
        processing_time_ms=latency,
    )


def _cascade(
    primary: _Provider,
    fallback: _Provider,
) -> CascadingVisionProvider:
    return CascadingVisionProvider(
        primary=primary,
        fallback=fallback,
        fallback_confidence_threshold=0.85,
    )


def test_high_confidence_matching_primary_does_not_use_fallback() -> None:
    primary = _Provider(
        _inference(
            "gpt-5.6-luna",
            (("pill-a", 0.91), ("pill-a", 0.94)),
            110,
        )
    )
    fallback = _Provider(
        _inference(
            "gpt-5.6",
            (("pill-a", 0.99), ("pill-a", 0.99)),
            260,
        )
    )

    result = _cascade(primary, fallback).identify(
        target_image=_image(),
        references=(),
        expected_pill_counts={"pill-a": 2},
    )

    assert primary.calls == 1
    assert fallback.calls == 0
    assert result.model == "gpt-5.6-luna"
    metadata = json.loads(result.raw_json)
    assert metadata["fallback_used"] is False
    assert metadata["fallback_reasons"] == []


def test_low_confidence_matching_primary_escalates_to_fallback() -> None:
    primary = _Provider(
        _inference(
            "gpt-5.6-luna",
            (("pill-a", 0.93), ("pill-a", 0.71)),
            105,
        )
    )
    fallback = _Provider(
        _inference(
            "gpt-5.6",
            (("pill-a", 0.98), ("pill-a", 0.97)),
            275,
        )
    )

    result = _cascade(primary, fallback).identify(
        target_image=_image(),
        references=(),
        expected_pill_counts={"pill-a": 2},
    )

    assert primary.calls == 1
    assert fallback.calls == 1
    assert result.model == "gpt-5.6"
    assert result.detections == fallback.inference.detections
    metadata = json.loads(result.raw_json)
    assert metadata["fallback_reasons"] == ["low_confidence"]


def test_high_confidence_mismatch_escalates_to_fallback() -> None:
    primary = _Provider(
        _inference(
            "gpt-5.6-luna",
            (("pill-a", 0.98),),
            100,
        )
    )
    fallback = _Provider(
        _inference(
            "gpt-5.6",
            (("pill-a", 0.97), ("pill-a", 0.96)),
            250,
        )
    )

    result = _cascade(primary, fallback).identify(
        target_image=_image(),
        references=(),
        expected_pill_counts={"pill-a": 2},
    )

    assert fallback.calls == 1
    assert result.model == "gpt-5.6"
    metadata = json.loads(result.raw_json)
    assert metadata["fallback_reasons"] == ["mismatch"]
    assert metadata["primary"]["detected_pill_counts"] == {"pill-a": 1}


def test_empty_primary_detection_is_mismatch_when_pills_are_expected() -> None:
    primary = _Provider(_inference("gpt-5.6-luna", (), 90))
    fallback = _Provider(
        _inference(
            "gpt-5.6",
            (("pill-a", 0.99), ("pill-a", 0.99)),
            250,
        )
    )

    result = _cascade(primary, fallback).identify(
        target_image=_image(),
        references=(),
        expected_pill_counts={"pill-a": 2},
    )

    assert fallback.calls == 1
    assert result.model == "gpt-5.6"
    metadata = json.loads(result.raw_json)
    assert metadata["fallback_reasons"] == ["mismatch"]


def test_fallback_is_final_even_when_fallback_still_mismatches() -> None:
    primary = _Provider(
        _inference(
            "gpt-5.6-luna",
            (("pill-a", 0.99),),
            100,
        )
    )
    fallback = _Provider(
        _inference(
            "gpt-5.6",
            (("pill-b", 0.99),),
            260,
        )
    )

    result = _cascade(primary, fallback).identify(
        target_image=_image(),
        references=(),
        expected_pill_counts={"pill-a": 2},
    )

    assert primary.calls == 1
    assert fallback.calls == 1
    assert result.model == "gpt-5.6"
    assert result.detections == fallback.inference.detections
    metadata = json.loads(result.raw_json)
    assert metadata["selected_model"] == "gpt-5.6"
