"""SQLite CompartmentPlacement repository."""

import sqlite3

from medicine_dispenser.domain.models import (
    CarrierPosition,
    CompartmentPlacement,
    RemovableCompartment,
    validate_placements,
)


class PlacementRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def save(self, placement: CompartmentPlacement) -> None:
        cursor = self._connection.execute(
            """
            UPDATE compartment_placement
            SET carrier_position = ?
            WHERE compartment_id = ?
            """,
            (placement.carrier_position.index, placement.compartment_id),
        )
        if cursor.rowcount == 0:
            self._connection.execute(
                """
                INSERT INTO compartment_placement(compartment_id, carrier_position)
                VALUES (?, ?)
                """,
                (placement.compartment_id, placement.carrier_position.index),
            )

    def get_for_compartment(self, compartment_id: str) -> CompartmentPlacement | None:
        normalized = RemovableCompartment(compartment_id).c_id
        row = self._connection.execute(
            """
            SELECT compartment_id, carrier_position
            FROM compartment_placement
            WHERE compartment_id = ?
            """,
            (normalized,),
        ).fetchone()
        return None if row is None else self._from_row(row)

    def list_all(self) -> tuple[CompartmentPlacement, ...]:
        rows = self._connection.execute(
            """
            SELECT compartment_id, carrier_position
            FROM compartment_placement
            ORDER BY carrier_position
            """
        ).fetchall()
        placements = tuple(self._from_row(row) for row in rows)
        return validate_placements(placements)

    def delete_for_compartment(self, compartment_id: str) -> None:
        normalized = RemovableCompartment(compartment_id).c_id
        self._connection.execute(
            "DELETE FROM compartment_placement WHERE compartment_id = ?",
            (normalized,),
        )

    @staticmethod
    def _from_row(row: sqlite3.Row) -> CompartmentPlacement:
        return CompartmentPlacement(
            compartment_id=str(row["compartment_id"]),
            carrier_position=CarrierPosition(int(row["carrier_position"])),
        )
