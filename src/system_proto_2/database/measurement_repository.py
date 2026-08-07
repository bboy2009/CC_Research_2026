import json
from src.system_proto_2.models.measurement import (MeasurementSession)
from src.system_proto_2.database.database import Database


class MeasurementRepository:
    """
    Repository for measurement results.
    """

    def __init__(self, database: Database):
        self.database = database

    @property
    def db(self):

        if self.database.db is None:
            raise RuntimeError("Database is not established.")

        return self.database.db


    def save(self, session: MeasurementSession) -> int:

        cursor = self.db.execute(
            """INSERT INTO MeasurementSession(
                image_filename, 
                created_datetime
            ) 
            VALUES(?, ?)""",
            (
                session.image_filename, 
                session.created_datetime.isoformat(),
            ),
        )

        measurement_session_id = cursor.lastrowid

        if measurement_session_id is None:
            raise RuntimeError("Failed to insert measurement session.")

        for pill in session.detected_pills:

            polygon = None

            if pill.bounding_polygon is not None:
                polygon = json.dumps(pill.bounding_polygon)

            self.db.execute(
                """INSERT INTO MeasurementObject(
                    measurement_session_id,
                    object_number,
                    pill_code,
                    confidence,
                    polygon
                )
                VALUES(?, ?, ?, ?, ?)""",
                (
                    measurement_session_id, 
                    pill.object_number,
                    pill.pill_code,
                    pill.confidence,
                    polygon,
                ),
            )

        self.db.commit()

        return measurement_session_id