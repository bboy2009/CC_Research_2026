"""Load calibration metadata/images and synchronize them with SQLite."""

from __future__ import annotations

import json
from pathlib import Path

from src.system_proto_3.database.calibration_repository import CalibrationRepository
from src.system_proto_3.database.pill_repository import PillRepository
from src.system_proto_3.models.calibration import CalibrationImage, PillCalibration
from src.system_proto_3.models.calibration_set import CalibrationSet
from src.system_proto_3.models.pill import PillType
from src.system_proto_3.models.reference_image import LabeledReferenceImage
from src.system_proto_3.vision.image_loader import ImageLoader


class CalibrationManager:
    def __init__(
        self,
        *,
        pill_repository: PillRepository,
        calibration_repository: CalibrationRepository,
        image_loader: ImageLoader | None = None,
    ) -> None:
        self._pill_repository = pill_repository
        self._calibration_repository = calibration_repository
        self._image_loader = image_loader or ImageLoader()

    def import_calibration(self, calibration_directory: Path) -> CalibrationSet:
        if not calibration_directory.exists():
            raise FileNotFoundError(calibration_directory)
        if not calibration_directory.is_dir():
            raise NotADirectoryError(calibration_directory)

        calibration_set = CalibrationSet()

        for pill_directory in sorted(calibration_directory.iterdir()):
            if not pill_directory.is_dir():
                continue

            metadata_file = pill_directory / "pill.json"
            if not metadata_file.exists():
                continue

            calibration = self._load_pill_calibration(metadata_file)
            pill = self._pill_repository.save(
                pill=PillType(
                    pill_type=calibration.pill_type,
                    description=calibration.description,
                )
            )
            calibration_set.pill_types.append(pill)

            if not calibration.reference_images:
                raise ValueError(
                    f"No reference images configured for {calibration.pill_type}."
                )

            for calibration_image in calibration.reference_images:
                image_data = self._image_loader.load_image(calibration_image.image_path)
                calibration_set.reference_images.append(
                    LabeledReferenceImage(
                        pill_type=pill.pill_type,
                        image=image_data,
                    )
                )
                self._calibration_repository.save(
                    pill=pill,
                    calibration_image=calibration_image,
                )

        if not calibration_set.pill_types:
            raise ValueError(f"No pill calibrations found in {calibration_directory}.")

        return calibration_set

    @staticmethod
    def _load_pill_calibration(metadata_file: Path) -> PillCalibration:
        with metadata_file.open("r", encoding="utf-8") as file:
            metadata = json.load(file)

        pill_type = metadata.get("pill_type")
        if not isinstance(pill_type, str) or not pill_type.strip():
            raise ValueError(f"{metadata_file}: pill_type must be a non-empty string.")

        description = metadata.get("description", "")
        if not isinstance(description, str):
            raise ValueError(f"{metadata_file}: description must be a string.")

        reference_images = metadata.get("reference_images", [])
        if not isinstance(reference_images, list) or not all(
            isinstance(filename, str) and filename.strip()
            for filename in reference_images
        ):
            raise ValueError(
                f"{metadata_file}: reference_images must be a list of filenames."
            )

        calibration = PillCalibration(
            pill_type=pill_type.strip(),
            description=description.strip(),
            manufacturer=metadata.get("manufacturer"),
            strength=metadata.get("strength"),
        )

        for filename in reference_images:
            image_path = metadata_file.parent / filename
            if not image_path.is_file():
                raise FileNotFoundError(
                    f"Reference image '{filename}' does not exist for {pill_type}."
                )
            calibration.reference_images.append(CalibrationImage(image_path=image_path))

        return calibration
