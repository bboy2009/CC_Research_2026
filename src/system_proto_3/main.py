"""Vision-prototype entry point."""
from dotenv import load_dotenv
from pathlib import Path
from src.system_proto_3.config.config import (
    ANNOTATION_OUTPUT_DIRECTORY,
    CALIBRATION_DIRECTORY,
    DATABASE_FILE,
    IMAGE_DIRECTORY,
    JSON_OUTPUT_DIRECTORY,
)
from src.system_proto_3.database.calibration_repository import CalibrationRepository
from src.system_proto_3.database.database import Database
from src.system_proto_3.database.measurement_repository import MeasurementRepository
from src.system_proto_3.database.pill_repository import PillRepository
from src.system_proto_3.models.vision_configuration import VisionConfiguration
from src.system_proto_3.vision.calibration_manager import CalibrationManager
from src.system_proto_3.vision.vision_service import VisionService


def main() -> None:
    load_dotenv()
    with Database(Path(DATABASE_FILE)) as database:
        calibration_manager = CalibrationManager(
            pill_repository=PillRepository(database=database),
            calibration_repository=CalibrationRepository(database=database),
        )
        measurement_repository = MeasurementRepository(database=database)
        calibration_set = calibration_manager.import_calibration(
            calibration_directory=Path(CALIBRATION_DIRECTORY)
        )
        results = VisionService().process_directory(
            image_directory=Path(IMAGE_DIRECTORY),
            calibration_set=calibration_set,
            configuration=VisionConfiguration(
                json_directory=Path(JSON_OUTPUT_DIRECTORY),
                annotation_directory=Path(ANNOTATION_OUTPUT_DIRECTORY),
                save_raw_json=True,
                generate_annotation=True,
                overwrite_existing=True,
            ),
        )
        for result in results:
            measurement_repository.save(result.measurement_session)

    print("=" * 60)
    print("Vision Prototype Summary")
    print("=" * 60)
    print(f"Images processed : {len(results)}")
    print(f"Pills detected   : {sum(len(r.measurement_session.detected_pills) for r in results)}")
    if results:
        print(f"Average time     : {sum(r.processing_time_ms for r in results) / len(results):.1f} ms")
        print(f"Vision model     : {results[0].model}")
    print("=" * 60)


if __name__ == "__main__":
    main()
