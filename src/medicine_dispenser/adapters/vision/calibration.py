"""Production calibration/reference-data loading without prototype dependencies."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict

from medicine_dispenser.adapters.vision.models import CalibrationReference
from medicine_dispenser.domain.enums import BasePosition
from medicine_dispenser.ports.camera_port import CapturedImage

_MIME_BY_EXTENSION = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}


class _CalibrationMetadata(TypedDict):
    medication_id: int
    pill_type: str
    description: str
    reference_images: list[str]


class CalibrationError(ValueError):
    """Raised when production calibration metadata is invalid or incomplete."""


@dataclass(frozen=True, slots=True)
class MedicationCalibration:
    medication_id: int
    pill_type: str
    description: str
    reference_images: tuple[Path, ...]


@dataclass(frozen=True, slots=True)
class CalibrationCatalog:
    """Immutable medication-to-pill-type calibration catalog."""

    entries: tuple[MedicationCalibration, ...]
    references: tuple[CalibrationReference, ...]

    @classmethod
    def load(cls, directory: Path) -> CalibrationCatalog:
        if not directory.exists():
            raise CalibrationError(f"Calibration directory does not exist: {directory}")
        if not directory.is_dir():
            raise CalibrationError(f"Calibration path is not a directory: {directory}")

        entries: list[MedicationCalibration] = []
        references: list[CalibrationReference] = []
        medication_ids: set[int] = set()
        pill_types: set[str] = set()

        for child in sorted(directory.iterdir()):
            if not child.is_dir():
                continue
            metadata_path = child / "medication.json"
            if not metadata_path.is_file():
                continue
            metadata = _load_metadata(metadata_path)
            medication_id = metadata["medication_id"]
            pill_type = metadata["pill_type"]
            description = metadata["description"]
            filenames = metadata["reference_images"]

            if medication_id in medication_ids:
                raise CalibrationError(f"Duplicate medication_id {medication_id} in calibration.")
            if pill_type in pill_types:
                raise CalibrationError(f"Duplicate pill_type {pill_type!r} in calibration.")
            medication_ids.add(medication_id)
            pill_types.add(pill_type)

            image_paths: list[Path] = []
            for filename in filenames:
                image_path = child / filename
                if not image_path.is_file():
                    raise CalibrationError(
                        f"Reference image {filename!r} does not exist for {pill_type}."
                    )
                extension = image_path.suffix.lower()
                mime_type = _MIME_BY_EXTENSION.get(extension)
                if mime_type is None:
                    raise CalibrationError(
                        f"Unsupported reference image format {extension!r} for {pill_type}."
                    )
                image_bytes = image_path.read_bytes()
                if not image_bytes:
                    raise CalibrationError(f"Reference image is empty: {image_path}")
                image_paths.append(image_path)
                references.append(
                    CalibrationReference(
                        medication_id=medication_id,
                        pill_type=pill_type,
                        description=description,
                        image=CapturedImage(
                            filename=image_path.name,
                            extension=extension,
                            mime_type=mime_type,
                            image_bytes=image_bytes,
                            base_position=BasePosition.A,
                        ),
                    )
                )

            if not image_paths:
                raise CalibrationError(f"No reference images configured for {pill_type}.")
            entries.append(
                MedicationCalibration(
                    medication_id=medication_id,
                    pill_type=pill_type,
                    description=description,
                    reference_images=tuple(image_paths),
                )
            )

        if not entries:
            raise CalibrationError(
                "No medication calibration folders containing medication.json "
                f"were found in {directory}."
            )
        return cls(entries=tuple(entries), references=tuple(references))

    def medication_id_for_pill_type(self, pill_type: str) -> int | None:
        for entry in self.entries:
            if entry.pill_type == pill_type:
                return entry.medication_id
        return None

    def pill_type_for_medication(self, medication_id: int) -> str | None:
        for entry in self.entries:
            if entry.medication_id == medication_id:
                return entry.pill_type
        return None

    def references_for_medications(
        self,
        medication_ids: set[int],
    ) -> tuple[CalibrationReference, ...]:
        return tuple(
            reference for reference in self.references if reference.medication_id in medication_ids
        )


def _load_metadata(metadata_path: Path) -> _CalibrationMetadata:
    try:
        raw = json.loads(metadata_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise CalibrationError(f"Invalid JSON in {metadata_path}: {error}") from error
    if not isinstance(raw, dict):
        raise CalibrationError(f"Calibration metadata must be a JSON object: {metadata_path}")

    medication_id = raw.get("medication_id")
    if isinstance(medication_id, bool) or not isinstance(medication_id, int) or medication_id <= 0:
        raise CalibrationError(f"{metadata_path}: medication_id must be a positive integer.")
    pill_type = raw.get("pill_type")
    if not isinstance(pill_type, str) or not pill_type.strip():
        raise CalibrationError(f"{metadata_path}: pill_type must be a non-empty string.")
    description = raw.get("description", "")
    if not isinstance(description, str):
        raise CalibrationError(f"{metadata_path}: description must be a string.")
    reference_images = raw.get("reference_images")
    if not isinstance(reference_images, list) or not reference_images:
        raise CalibrationError(f"{metadata_path}: reference_images must be a non-empty list.")
    if not all(isinstance(item, str) and item.strip() for item in reference_images):
        raise CalibrationError(f"{metadata_path}: reference_images must contain filenames.")

    return _CalibrationMetadata(
        medication_id=medication_id,
        pill_type=pill_type.strip(),
        description=description.strip(),
        reference_images=[str(item).strip() for item in reference_images],
    )
