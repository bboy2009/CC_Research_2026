"""
Application entry point.
"""

from pathlib import Path
from src.system_proto_2.vision.calibration_manager import CalibrationManager
from src.system_proto_2.config.config import (
    ANNOTATION_OUTPUT_DIRECTORY,
    CALIBRATION_DIRECTORY,
    DATABASE_FILE,
    IMAGE_DIRECTORY,
    JSON_OUTPUT_DIRECTORY,
)
from src.system_proto_2.database.database import Database
from src.system_proto_2.database.pill_repository import PillRepository
from src.system_proto_2.database.calibration_repository import CalibrationRepository
from src.system_proto_2.models.vision_configuration import VisionConfiguration
from src.system_proto_2.vision.vision_service import VisionService


def main() -> None:
    """
    Executes the Vision prototype.
    """

    with Database(Path(DATABASE_FILE)) as database:

        # Repositories
        pill_repository = PillRepository(database=database)
        calibration_repository = CalibrationRepository(database=database)

        # Managers
        calibration_manager = CalibrationManager(
            pill_repository=pill_repository,
            calibration_repository=calibration_repository,
        )

        # Services        #
        vision_service = VisionService()

        # Runtime configuration
        configuration = VisionConfiguration(
            json_directory=Path(JSON_OUTPUT_DIRECTORY),
            annotation_directory=Path(ANNOTATION_OUTPUT_DIRECTORY),
            save_raw_json=True,
            generate_annotation=True,
            overwrite_existing=True,
        )

        # Load calibration
        calibration_set = (
            calibration_manager.import_calibration(calibration_directory=Path(CALIBRATION_DIRECTORY))
        )

        # Execute Vision
        results = vision_service.process_directory(
            image_directory=Path(IMAGE_DIRECTORY),
            calibration_set=calibration_set,
            configuration=configuration,
        )

    # Database has already been closed.
    print()
    print("=" * 60)
    print("Vision Prototype Summary")
    print("=" * 60)
    print(f"Images processed : {len(results)}")
    total_pills = sum(len(result.measurement_session.detected_pills) for result in results)
    print(f"Pills detected  : {total_pills}")

    if results:
        average_processing_time = (sum(result.processing_time_ms for result in results) / len(results))
        print(f"Average time    : " f"{average_processing_time:.1f} ms")
        print(f"Vision model    : " f"{results[0].model}")
    print("=" * 60)
    print()


if __name__ == "__main__":
    main()