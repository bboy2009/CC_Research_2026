"""SQLite Medication repository."""

import sqlite3

from medicine_dispenser.domain.models import Medication
from medicine_dispenser.persistence.repositories._serialization import (
    deserialize_bool,
    serialize_bool,
)


class MedicationRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def save(self, medication: Medication) -> None:
        self._connection.execute(
            """
            INSERT INTO medication(medication_id, name, strength, description, active)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(medication_id) DO UPDATE SET
                name = excluded.name,
                strength = excluded.strength,
                description = excluded.description,
                active = excluded.active
            """,
            (
                medication.medication_id,
                medication.name,
                medication.strength,
                medication.description,
                serialize_bool(medication.active),
            ),
        )

    def get(self, medication_id: int) -> Medication | None:
        row = self._connection.execute(
            """
            SELECT medication_id, name, strength, description, active
            FROM medication
            WHERE medication_id = ?
            """,
            (medication_id,),
        ).fetchone()
        return None if row is None else self._from_row(row)

    def list_all(self) -> tuple[Medication, ...]:
        rows = self._connection.execute(
            """
            SELECT medication_id, name, strength, description, active
            FROM medication
            ORDER BY medication_id
            """
        ).fetchall()
        return tuple(self._from_row(row) for row in rows)

    @staticmethod
    def _from_row(row: sqlite3.Row) -> Medication:
        strength = row["strength"]
        description = row["description"]
        return Medication(
            medication_id=int(row["medication_id"]),
            name=str(row["name"]),
            strength=None if strength is None else str(strength),
            description=None if description is None else str(description),
            active=deserialize_bool(int(row["active"])),
        )
