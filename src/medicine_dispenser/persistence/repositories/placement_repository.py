"""SQLite ContainerPlacement repository."""

import sqlite3

from medicine_dispenser.domain.enums import ContainerPlacementTrust, IdentityProvenance
from medicine_dispenser.domain.models import (
    CarrierSlot,
    Container,
    ContainerPlacement,
    validate_placements,
)


class PlacementRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def save(self, placement: ContainerPlacement) -> None:
        cursor = self._connection.execute(
            """
            UPDATE container_placement
            SET carrier_slot = ?, trust_state = ?, identity_provenance = ?
            WHERE container_id = ?
            """,
            (
                placement.carrier_slot.index,
                placement.trust.value,
                placement.identity_provenance.value,
                placement.container_id,
            ),
        )
        if cursor.rowcount == 0:
            self._connection.execute(
                """
                INSERT INTO container_placement(
                    container_id, carrier_slot, trust_state, identity_provenance
                ) VALUES (?, ?, ?, ?)
                """,
                (
                    placement.container_id,
                    placement.carrier_slot.index,
                    placement.trust.value,
                    placement.identity_provenance.value,
                ),
            )

    def get_for_container(self, container_id: str) -> ContainerPlacement | None:
        normalized = Container(container_id).c_id
        row = self._connection.execute(
            "SELECT * FROM container_placement WHERE container_id = ?",
            (normalized,),
        ).fetchone()
        return None if row is None else self._from_row(row)

    def get_for_compartment(self, container_id: str) -> ContainerPlacement | None:
        return self.get_for_container(container_id)

    def delete_for_compartment(self, container_id: str) -> None:
        self.delete_for_container(container_id)

    def list_all(self) -> tuple[ContainerPlacement, ...]:
        rows = self._connection.execute(
            "SELECT * FROM container_placement ORDER BY carrier_slot"
        ).fetchall()
        return validate_placements(tuple(self._from_row(row) for row in rows))

    def delete_for_container(self, container_id: str) -> None:
        normalized = Container(container_id).c_id
        self._connection.execute(
            "DELETE FROM container_placement WHERE container_id = ?",
            (normalized,),
        )

    @staticmethod
    def _from_row(row: sqlite3.Row) -> ContainerPlacement:
        return ContainerPlacement(
            container_id=str(row["container_id"]),
            carrier_slot=CarrierSlot(int(row["carrier_slot"])),
            trust=ContainerPlacementTrust(str(row["trust_state"])),
            identity_provenance=IdentityProvenance(str(row["identity_provenance"])),
        )
