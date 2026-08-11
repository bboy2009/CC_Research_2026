from src.system_proto_3.database.database import Database
from src.system_proto_3.models.calibration import CalibrationImage
from src.system_proto_3.models.pill import PillType


class CalibrationRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    @property
    def db(self):
        return self.database.db

    def save(self, *, pill: PillType, calibration_image: CalibrationImage) -> None:
        """Persist a reference-image association once."""
        if pill.pill_type_id is None:
            raise ValueError("PillType must have a valid pill_type_id.")

        self.db.execute(
            """INSERT INTO CalibrationImage(pill_type_id, filename)
               VALUES(?, ?)
               ON CONFLICT(pill_type_id, filename) DO NOTHING""",
            (pill.pill_type_id, str(calibration_image.image_path)),
        )
        self.db.commit()
