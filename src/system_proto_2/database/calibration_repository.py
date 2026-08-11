from src.system_proto_2.models.calibration import CalibrationImage
from src.system_proto_2.database.database import Database
from src.system_proto_2.models.pill import PillType

class CalibrationRepository:
    """
    Repository for calibration images.
    """

    def __init__(self, database: Database):
        self.database = database


    @property
    def db(self):
        if self.database.db is None:
            raise RuntimeError("Database is not established.")

        return self.database.db


    def insert(self, *, pill: PillType, calibration_image: CalibrationImage) -> None:
        """
        Inserts a calibration image for a pill.
        """

        if pill.pill_type_id is None:
            raise ValueError("PillType must have a valid pill_type_id.")

        self.db.execute(
            """INSERT INTO CalibrationImage(pill_type_id, filename) VALUES(?, ?)""",
            (pill.pill_type_id, str(calibration_image.image_path)),
        )

        self.db.commit()