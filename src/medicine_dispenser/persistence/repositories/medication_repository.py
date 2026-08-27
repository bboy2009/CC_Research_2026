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
            INSERT INTO medication(
                medication_id, name, strength, description, active, form,
                manufacturer, strength_value, strength_unit
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(medication_id) DO UPDATE SET
                name = excluded.name,
                strength = excluded.strength,
                description = excluded.description,
                active = excluded.active,
                form = excluded.form,
                manufacturer = excluded.manufacturer,
                strength_value = excluded.strength_value,
                strength_unit = excluded.strength_unit
            """,
            (
                medication.medication_id,
                medication.name,
                medication.strength,
                medication.description,
                serialize_bool(medication.active),
                medication.form,
                medication.manufacturer,
                medication.strength_value,
                medication.strength_unit,
            ),
        )

    def get(self, medication_id: int) -> Medication | None:
        row = self._connection.execute(
            """
            SELECT medication_id, name, strength, description, active, form,
                   manufacturer, strength_value, strength_unit
            FROM medication
            WHERE medication_id = ?
            """,
            (medication_id,),
        ).fetchone()
        return None if row is None else self._from_row(row)

    def next_id(self) -> int:
        row = self._connection.execute(
            "SELECT COALESCE(MAX(medication_id), 0) + 1 AS next_id FROM medication"
        ).fetchone()
        return int(row["next_id"])

    def list_all(self) -> tuple[Medication, ...]:
        rows = self._connection.execute(
            """
            SELECT medication_id, name, strength, description, active, form,
                   manufacturer, strength_value, strength_unit
            FROM medication
            ORDER BY medication_id
            """
        ).fetchall()
        return tuple(self._from_row(row) for row in rows)

    @staticmethod
    def _from_row(row: sqlite3.Row) -> Medication:
        return Medication(
            medication_id=int(row["medication_id"]),
            name=str(row["name"]),
            strength=None if row["strength"] is None else str(row["strength"]),
            description=None if row["description"] is None else str(row["description"]),
            active=deserialize_bool(int(row["active"])),
            form=None if row["form"] is None else str(row["form"]),
            manufacturer=None if row["manufacturer"] is None else str(row["manufacturer"]),
            strength_value=None if row["strength_value"] is None else int(row["strength_value"]),
            strength_unit=None if row["strength_unit"] is None else str(row["strength_unit"]),
        )
