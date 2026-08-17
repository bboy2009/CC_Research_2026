"""SQLite RemovableCompartment repository."""

import sqlite3

from medicine_dispenser.domain.enums import CompartmentLifecycle
from medicine_dispenser.domain.models import RemovableCompartment
from medicine_dispenser.persistence.repositories._serialization import (
    deserialize_bool,
    serialize_bool,
)


class CompartmentRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def save(self, compartment: RemovableCompartment) -> None:
        self._connection.execute(
            """
            INSERT INTO removable_compartment(compartment_id, lifecycle, active)
            VALUES (?, ?, ?)
            ON CONFLICT(compartment_id) DO UPDATE SET
                lifecycle = excluded.lifecycle,
                active = excluded.active
            """,
            (
                compartment.c_id,
                compartment.lifecycle.value,
                serialize_bool(compartment.active),
            ),
        )

    def get(self, compartment_id: str) -> RemovableCompartment | None:
        normalized = RemovableCompartment(compartment_id).c_id
        row = self._connection.execute(
            "SELECT * FROM removable_compartment WHERE compartment_id = ?",
            (normalized,),
        ).fetchone()
        return None if row is None else self._from_row(row)

    def list_all(self) -> tuple[RemovableCompartment, ...]:
        rows = self._connection.execute(
            "SELECT * FROM removable_compartment ORDER BY compartment_id"
        ).fetchall()
        return tuple(self._from_row(row) for row in rows)

    @staticmethod
    def _from_row(row: sqlite3.Row) -> RemovableCompartment:
        return RemovableCompartment(
            c_id=str(row["compartment_id"]),
            lifecycle=CompartmentLifecycle(str(row["lifecycle"])),
            active=deserialize_bool(int(row["active"])),
        )
