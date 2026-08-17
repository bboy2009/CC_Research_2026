"""SQLite Patient repository."""

import sqlite3

from medicine_dispenser.domain.models import Patient
from medicine_dispenser.persistence.repositories._serialization import (
    deserialize_bool,
    serialize_bool,
)


class PatientRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def save(self, patient: Patient) -> None:
        self._connection.execute(
            """
            INSERT INTO patient(patient_id, display_name, timezone, active)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(patient_id) DO UPDATE SET
                display_name = excluded.display_name,
                timezone = excluded.timezone,
                active = excluded.active
            """,
            (
                patient.patient_id,
                patient.display_name,
                patient.timezone,
                serialize_bool(patient.active),
            ),
        )

    def get(self, patient_id: int) -> Patient | None:
        row = self._connection.execute(
            "SELECT patient_id, display_name, timezone, active FROM patient WHERE patient_id = ?",
            (patient_id,),
        ).fetchone()
        return None if row is None else self._from_row(row)

    def list_all(self) -> tuple[Patient, ...]:
        rows = self._connection.execute(
            "SELECT patient_id, display_name, timezone, active FROM patient ORDER BY patient_id"
        ).fetchall()
        return tuple(self._from_row(row) for row in rows)

    @staticmethod
    def _from_row(row: sqlite3.Row) -> Patient:
        return Patient(
            patient_id=int(row["patient_id"]),
            display_name=str(row["display_name"]),
            timezone=str(row["timezone"]),
            active=deserialize_bool(int(row["active"])),
        )
