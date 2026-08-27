"""SQLite ContainerMedication repository."""

import sqlite3

from medicine_dispenser.domain.models import Container, ContainerMedication


class ContainerMedicationRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def save(self, content: ContainerMedication) -> None:
        self._connection.execute(
            """
            INSERT INTO container_medication(container_id, medication_id, quantity)
            VALUES (?, ?, ?)
            ON CONFLICT(container_id, medication_id) DO UPDATE SET
                quantity = excluded.quantity
            """,
            (content.container_id, content.medication_id, content.quantity),
        )

    def list_for_container(self, container_id: str) -> tuple[ContainerMedication, ...]:
        normalized = Container(container_id).c_id
        rows = self._connection.execute(
            """
            SELECT container_id, medication_id, quantity
            FROM container_medication
            WHERE container_id = ?
            ORDER BY medication_id
            """,
            (normalized,),
        ).fetchall()
        return tuple(
            ContainerMedication(
                container_id=str(row["container_id"]),
                medication_id=int(row["medication_id"]),
                quantity=int(row["quantity"]),
            )
            for row in rows
        )

    def delete_for_container(self, container_id: str) -> None:
        normalized = Container(container_id).c_id
        self._connection.execute(
            "DELETE FROM container_medication WHERE container_id = ?",
            (normalized,),
        )

    # Historical M0-M6 compatibility methods.
    def list_for_compartment(self, container_id: str) -> tuple[ContainerMedication, ...]:
        return self.list_for_container(container_id)

    def delete_for_compartment(self, container_id: str) -> None:
        self.delete_for_container(container_id)
