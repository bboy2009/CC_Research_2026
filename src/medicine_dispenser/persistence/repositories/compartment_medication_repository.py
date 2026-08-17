"""SQLite CompartmentMedication repository."""

import sqlite3

from medicine_dispenser.domain.models import CompartmentMedication, RemovableCompartment


class CompartmentMedicationRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def save(self, content: CompartmentMedication) -> None:
        self._connection.execute(
            """
            INSERT INTO compartment_medication(compartment_id, medication_id, quantity)
            VALUES (?, ?, ?)
            ON CONFLICT(compartment_id, medication_id) DO UPDATE SET
                quantity = excluded.quantity
            """,
            (content.compartment_id, content.medication_id, content.quantity),
        )

    def list_for_compartment(self, compartment_id: str) -> tuple[CompartmentMedication, ...]:
        normalized = RemovableCompartment(compartment_id).c_id
        rows = self._connection.execute(
            """
            SELECT compartment_id, medication_id, quantity
            FROM compartment_medication
            WHERE compartment_id = ?
            ORDER BY medication_id
            """,
            (normalized,),
        ).fetchall()
        return tuple(
            CompartmentMedication(
                compartment_id=str(row["compartment_id"]),
                medication_id=int(row["medication_id"]),
                quantity=int(row["quantity"]),
            )
            for row in rows
        )

    def delete_for_compartment(self, compartment_id: str) -> None:
        normalized = RemovableCompartment(compartment_id).c_id
        self._connection.execute(
            "DELETE FROM compartment_medication WHERE compartment_id = ?",
            (normalized,),
        )
