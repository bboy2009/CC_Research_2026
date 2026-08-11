"""
Calibration manager.
Responsible for loading pill calibration data from disk, loading reference images, 
and synchronizing the calibration with the database.
"""

from __future__ import annotations
import json
from pathlib import Path
from src.system_proto_2.database.calibration_repository import CalibrationRepository
from src.system_proto_2.database.pill_repository import PillRepository
from src.system_proto_2.models.calibration import (CalibrationImage, PillCalibration)
from src.system_proto_2.models.calibration_set import CalibrationSet
from src.system_proto_2.models.pill import PillType
from src.system_proto_2.vision.image_loader import ImageLoader  


class CalibrationManager:
    """
    Loads pill calibrations from disk.
    Responsibilities:
    1. Read pill.json files
    2. Load reference images
    3. Synchronize the database
    4. Return a CalibrationSet
    """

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
        """
        Imports every pill calibration from disk.
        Input: calibration_directory (Root calibration directory)
        Output: CalibrationSet (Complete calibration set used by the Vision subsystem)
        """

        if not calibration_directory.exists():
            raise FileNotFoundError(calibration_directory)

        calibration_set = CalibrationSet()

        for pill_directory in sorted(calibration_directory.iterdir()):

            if not pill_directory.is_dir():
                continue

            metadata_file = pill_directory / "pill.json"
            if not metadata_file.exists():
                continue

            calibration = self._load_pill_calibration(metadata_file)

            # Persist (or retrieve) the pill.
            pill = self._get_or_create_pill(code=calibration.code, description=calibration.description)
            calibration_set.pill_types.append(pill)

            # Load reference images
            for calibration_image in calibration.reference_images:

                image_data = self._image_loader.load_image(calibration_image.image_path)
                calibration_set.reference_images.append(image_data)
                self._calibration_repository.insert(pill=pill, calibration_image=calibration_image)

        return calibration_set


    def _load_pill_calibration(self, metadata_file: Path) -> PillCalibration:
        """
        Loads a single pill calibration from disk.
        """

        with metadata_file.open("r", encoding="utf-8") as file:
            metadata = json.load(file)

        calibration = PillCalibration(
            code=metadata["code"],
            description=metadata["description"],
            manufacturer=metadata.get("manufacturer"),
            strength=metadata.get("strength"),
        )

        for filename in metadata.get("reference_images", []):
            calibration.reference_images.append(
                CalibrationImage(image_path=(metadata_file.parent / filename))
            )

        return calibration


    def _get_or_create_pill(self, *, code: str, description: str) -> PillType:
        """
        Ensures a pill exists in the database and returns the persisted PillType.
        """

        pill = PillType(code=code, description=description)
        return self._pill_repository.insert(pill=pill)