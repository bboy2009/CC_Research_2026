import json
from src.system_proto_3.models.measurement import MeasurementSession
from src.system_proto_3.database.database import Database


class MeasurementRepository:
    def __init__(self, database: Database):
        self.database = database

    @property
    def db(self):
        return self.database.db

    def save(self, session: MeasurementSession) -> int:
        """Persist one complete session atomically."""
        with self.db:
            cursor = self.db.execute(
                """INSERT INTO MeasurementSession(image_filename, created_datetime)
                   VALUES(?, ?)""",
                (session.image_filename, session.created_datetime.isoformat()),
            )
            session_id = cursor.lastrowid
            if session_id is None:
                raise RuntimeError("Failed to insert measurement session.")

            for pill in session.detected_pills:
                polygon = json.dumps(pill.bounding_polygon) if pill.bounding_polygon else None
                self.db.execute(
                    """INSERT INTO MeasurementObject(
                           measurement_session_id, object_number, pill_type, confidence, polygon
                       ) VALUES(?, ?, ?, ?, ?)""",
                    (
                        session_id,
                        pill.object_number,
                        pill.pill_type,
                        pill.confidence,
                        polygon,
                    ),
                )
        return int(session_id)
