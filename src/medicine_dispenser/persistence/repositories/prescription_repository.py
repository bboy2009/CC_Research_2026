"""SQLite Prescription repository."""

import sqlite3
from datetime import date

from medicine_dispenser.domain.models import Prescription
from medicine_dispenser.persistence.repositories._serialization import (
    deserialize_bool,
    serialize_bool,
)


class PrescriptionRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def save(self, prescription: Prescription) -> None:
        self._connection.execute(
            """
            INSERT INTO prescription(
                prescription_id, patient_id, medication_id, dose_quantity, frequency,
                instructions, start_date, timezone, end_date, safety_policy, active,
                meal_relationship, duration_type, course_quantity
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(prescription_id) DO UPDATE SET
                patient_id=excluded.patient_id,
                medication_id=excluded.medication_id,
                dose_quantity=excluded.dose_quantity,
                frequency=excluded.frequency,
                instructions=excluded.instructions,
                start_date=excluded.start_date,
                timezone=excluded.timezone,
                end_date=excluded.end_date,
                safety_policy=excluded.safety_policy,
                active=excluded.active,
                meal_relationship=excluded.meal_relationship,
                duration_type=excluded.duration_type,
                course_quantity=excluded.course_quantity
            """,
            (
                prescription.prescription_id,
                prescription.patient_id,
                prescription.medication_id,
                prescription.dose_quantity,
                prescription.frequency,
                prescription.instructions,
                prescription.start_date.isoformat(),
                prescription.timezone,
                None if prescription.end_date is None else prescription.end_date.isoformat(),
                prescription.safety_policy,
                serialize_bool(prescription.active),
                prescription.meal_relationship,
                prescription.duration_type,
                prescription.course_quantity,
            ),
        )

    def get(self, prescription_id: int) -> Prescription | None:
        row = self._connection.execute(
            "SELECT * FROM prescription WHERE prescription_id = ?", (prescription_id,)
        ).fetchone()
        return None if row is None else self._from_row(row)

    def next_id(self) -> int:
        row = self._connection.execute(
            "SELECT COALESCE(MAX(prescription_id), 0) + 1 AS next_id FROM prescription"
        ).fetchone()
        return int(row["next_id"])

    def list_all(self) -> tuple[Prescription, ...]:
        rows = self._connection.execute(
            "SELECT * FROM prescription ORDER BY prescription_id"
        ).fetchall()
        return tuple(self._from_row(row) for row in rows)

    @staticmethod
    def _from_row(row: sqlite3.Row) -> Prescription:
        return Prescription(
            prescription_id=int(row["prescription_id"]),
            patient_id=int(row["patient_id"]),
            medication_id=int(row["medication_id"]),
            dose_quantity=int(row["dose_quantity"]),
            frequency=str(row["frequency"]),
            instructions=None if row["instructions"] is None else str(row["instructions"]),
            start_date=date.fromisoformat(str(row["start_date"])),
            timezone=str(row["timezone"]),
            end_date=None if row["end_date"] is None else date.fromisoformat(str(row["end_date"])),
            safety_policy=None if row["safety_policy"] is None else str(row["safety_policy"]),
            active=deserialize_bool(int(row["active"])),
            meal_relationship=str(row["meal_relationship"]),
            duration_type=str(row["duration_type"]),
            course_quantity=None if row["course_quantity"] is None else int(row["course_quantity"]),
        )
